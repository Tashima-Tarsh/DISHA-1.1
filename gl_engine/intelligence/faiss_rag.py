"""Checksum-bound FAISS retrieval over observed evidence with Bedrock embeddings."""
import hashlib
import json
import math
from datetime import datetime
import random
import time
import threading
from concurrent.futures import ThreadPoolExecutor

from botocore.exceptions import ClientError

import faiss
import numpy as np

from .evidence_index import EvidenceDocument


class LocalSentenceTransformerEmbedder:
    """Local CPU embeddings for explicitly bound expanded FAISS artifacts."""
    def __init__(self, model_id="sentence-transformers/all-MiniLM-L6-v2", dimensions=384, *, cache_folder=None):
        if model_id != "sentence-transformers/all-MiniLM-L6-v2" or dimensions != 384:
            raise ValueError("Expanded RAG requires the reviewed MiniLM model and 384 dimensions")
        from sentence_transformers import SentenceTransformer
        self.model_id, self.dimensions = model_id, dimensions
        self._model = SentenceTransformer(model_id, device="cpu", cache_folder=cache_folder)

    def embed(self, text):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 8000:
            raise ValueError("Embedding text must be 1-8000 characters")
        return self._model.encode([text], normalize_embeddings=True, show_progress_bar=False)[0].tolist()


class BedrockTitanEmbedder:
    def __init__(self, client, *, model_id="amazon.titan-embed-text-v2:0", dimensions=256, max_attempts=5, sleep=time.sleep):
        if model_id != "amazon.titan-embed-text-v2:0" or dimensions not in (256, 512, 1024):
            raise ValueError("Approved Titan Embeddings V2 model and dimensions required")
        if type(max_attempts) is not int or not 1 <= max_attempts <= 5:
            raise ValueError("Embedding attempts must be 1-5")
        self.client = client
        self.model_id = model_id
        self.dimensions = dimensions
        self.max_attempts = max_attempts
        self.sleep = sleep
        self._next_request = 0.0
        self._lock = threading.Lock()

    def _reserve_request(self):
        with self._lock:
            now=time.monotonic()
            self._next_request=max(now,self._next_request)+1.1
            return max(0.0,self._next_request-now)


    def embed(self, text):
        if not isinstance(text, str) or not text.strip() or len(text) > 8000:
            raise ValueError("Embedding text must be 1-8000 characters")
        for attempt in range(self.max_attempts):
            try:
                delay=self._reserve_request()
                if delay:
                    self.sleep(delay)
                response = self.client.invoke_model(
                    modelId=self.model_id, contentType="application/json", accept="application/json",
                    body=json.dumps({"inputText":text, "dimensions":self.dimensions, "normalize":True}),
                )
                break
            except ClientError as exc:
                code = exc.response.get("Error",{}).get("Code")
                if code not in {"ThrottlingException","ServiceUnavailableException","ModelTimeoutException"} or attempt==self.max_attempts-1:
                    raise
                self.sleep((2 ** attempt) * 0.25 + random.random() * 0.1)
        body = json.loads(response["body"].read())
        vector = body.get("embedding")
        if (not isinstance(vector, list) or len(vector) != self.dimensions
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in vector)):
            raise ValueError("Invalid Titan embedding response")
        return vector

    def embed_batch(self, texts):
        if not isinstance(texts,list) or not 1 <= len(texts) <= 100:
            raise ValueError("Embedding batches require 1-100 texts")
        with ThreadPoolExecutor(max_workers=4) as executor:
            return list(executor.map(self.embed,texts))


def documents_from_bbl_players(players, *, source_manifest_sha256, source_archive_sha256):
    """Serialize observed aggregate records, not inferred form, role or future performance."""
    if not isinstance(players, dict) or not 1 <= len(players) <= 10000:
        raise ValueError("Observed BBL player evidence required")
    documents = []
    for player_id, row in sorted(players.items()):
        identity = row["identity"]
        batting, bowling = row["batting"], row["bowling"]
        def observed_number(group, key, precision=2):
            value = group.get(key)
            return "unavailable" if value is None else f"{value:.{precision}f}"
        strike_rate = observed_number(batting, "strike_rate")
        average = observed_number(batting, "average")
        catches = (row.get("fielding") or {}).get("catches")
        catching = "Fielding catches unavailable" if catches is None else f"Fielding: {catches} catches"
        economy = "not available" if bowling["economy"] is None else f"{bowling['economy']:.2f}"
        text = (
            f"{identity['unique_name']} (canonical ID {player_id}) observed Big Bash League record: "
            f"{row['matches']} matches, last observed {row['last_match_date']}. "
            f"Batting: {batting['runs']} runs from {batting['balls_faced']} balls, "
            f"{batting['dismissals']} dismissals, strike rate {strike_rate}, "
            f"average {average}, {batting['fours']} fours, {batting['sixes']} sixes. "
            f"Bowling: {bowling['wickets']} wickets from {bowling['legal_balls']} legal balls, "
            f"{bowling['conceded']} conceded, economy {economy}. {catching}. "
            f"These are historical observations, not a prediction or confirmed current XI."
        )
        documents.append(EvidenceDocument(
            key=f"bbl:player:{player_id}", player_id=player_id, text=text,
            observed_at=row["last_match_date"] + "T00:00:00Z", source="Cricsheet Big Bash League",
            source_sha256=source_manifest_sha256,
            metadata={"kind":"observed_player_record", "name":identity["unique_name"],
                      "source_archive_sha256":source_archive_sha256},
        ))
    return documents


class FaissEvidenceStore:
    def __init__(self, documents, embedder, index):
        self.documents = tuple(documents)
        self.embedder = embedder
        self.index = index
        self._vectors = np.asarray([self.index.index.reconstruct(idx) for idx in range(len(documents))], dtype=np.float32)
        self.manifest = {
            "schema":"disha.faiss-evidence.v1", "retrieval_backend":"FAISS_INDEX_FLAT_IP_COSINE",
            "embedding_model":self.embedder.model_id, "dimensions":self.embedder.dimensions,
            "document_count":len(self.documents),
            "index_sha256":hashlib.sha256(faiss.serialize_index(self.index).tobytes()).hexdigest(),
            "documents_sha256":hashlib.sha256(json.dumps([document_to_dict(document) for document in self.documents],
                                   sort_keys=True, separators=(",", ":"), allow_nan=False).encode()).hexdigest(),
            "source_manifest_sha256":self.documents[0].source_sha256,
        }

    @classmethod
    def build(cls, documents, embedder):
        if not documents or len(documents) > 10000:
            raise ValueError("FAISS evidence store requires 1-10000 documents")
        return cls.from_vectors(documents,embedder,[embedder.embed(document.text) for document in documents])

    @classmethod
    def from_vectors(cls,documents,embedder,vectors):
        vectors = np.asarray(vectors, dtype=np.float32)
        if not documents or len(documents)>10000 or vectors.ndim != 2 or vectors.shape != (len(documents), embedder.dimensions) or not np.isfinite(vectors).all():
            raise ValueError("Embedding dimensions do not match evidence index")
        faiss.normalize_L2(vectors)
        index = faiss.IndexIDMap2(faiss.IndexFlatIP(embedder.dimensions))
        index.add_with_ids(vectors, np.arange(len(documents), dtype=np.int64))
        return cls(documents, embedder, index)

    def query(self, text, *, player_id=None, limit=5, cohort=None, before=None):
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 1000:
            raise ValueError("Evidence query must be 1-1000 characters")
        if type(limit) is not int or not 1 <= limit <= 20:
            raise ValueError("Evidence result limit must be 1-20")
        cutoff = None
        if before is not None:
            cutoff = datetime.fromisoformat(before.replace("Z", "+00:00"))
            if cutoff.tzinfo is None:
                raise ValueError("Evidence cutoff must contain a timezone")
        indices = [idx for idx, document in enumerate(self.documents)
                   if (player_id is None or document.player_id == player_id)
                   and (cohort is None or document.metadata.get("cohort") == cohort)
                   and (cutoff is None or datetime.fromisoformat(document.observed_at.replace("Z", "+00:00")) < cutoff)]
        if not indices:
            return self._result([], "NO_EVIDENCE")
        query = np.asarray([self.embedder.embed(text)], dtype=np.float32)
        faiss.normalize_L2(query)
        # Apply canonical-ID filters before similarity scoring, never after truncation.
        subset = faiss.IndexIDMap2(faiss.IndexFlatIP(self.embedder.dimensions))
        subset.add_with_ids(self._vectors[indices], np.asarray(indices, dtype=np.int64))
        scores, selected = subset.search(query, min(limit, len(indices)))
        matches = [(float(score), int(idx)) for score, idx in zip(scores[0], selected[0]) if idx >= 0]
        return self._result(matches, "EVIDENCE_FOUND" if matches else "NO_EVIDENCE")

    def _result(self, matches, status):
        documents = []
        citations = []
        for score, idx in matches:
            document = self.documents[idx]
            documents.append({**document.metadata, "key":document.key, "player_id":document.player_id,
                              "text":document.text, "observed_at":document.observed_at,
                              "source_sha256":document.source_sha256, "similarity":round(score, 6)})
            citations.append({"key":document.key, "source":document.source,
                              "source_sha256":document.source_sha256, "observed_at":document.observed_at})
        return {"status":status, "documents":documents, "citations":citations,
                "retrieval_backend":"FAISS_INDEX_FLAT_IP_COSINE", "embedding_model":self.embedder.model_id,
                "llm_used":False}

    def to_artifact(self):
        serialized = faiss.serialize_index(self.index).tobytes()
        raw_documents = json.dumps([document_to_dict(document) for document in self.documents],
                                   sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        return {"index_bytes":serialized, "manifest":self.manifest, "documents":json.loads(raw_documents)}

    @classmethod
    def from_artifact(cls, artifact, *, embedder=None):
        manifest = artifact["manifest"]
        if manifest.get("schema") != "disha.faiss-evidence.v1":
            raise ValueError("Invalid FAISS evidence artifact schema")
        raw_documents = json.dumps(artifact["documents"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        if (hashlib.sha256(artifact["index_bytes"]).hexdigest() != manifest["index_sha256"]
                or hashlib.sha256(raw_documents).hexdigest() != manifest["documents_sha256"]):
            raise ValueError("FAISS evidence artifact checksum mismatch")
        documents = [EvidenceDocument(**row) for row in artifact["documents"]]
        if len(documents) != manifest["document_count"]:
            raise ValueError("FAISS evidence document count mismatch")
        if embedder is None:
            embedder = _ArtifactEmbedder(manifest["embedding_model"], manifest["dimensions"])
        elif embedder.model_id != manifest["embedding_model"] or embedder.dimensions != manifest["dimensions"]:
            raise ValueError("Embedding model does not match FAISS artifact")
        index = faiss.deserialize_index(np.frombuffer(artifact["index_bytes"], dtype=np.uint8))
        if index.d != manifest["dimensions"] or index.ntotal != len(documents):
            raise ValueError("FAISS evidence index shape mismatch")
        return cls(documents, embedder, index)


class _ArtifactEmbedder:
    def __init__(self, model_id, dimensions):
        self.model_id = model_id
        self.dimensions = dimensions

    def embed(self, text):
        raise RuntimeError("A query embedder is required for FAISS retrieval")


def document_to_dict(document):
    return {"key":document.key, "player_id":document.player_id, "text":document.text,
            "observed_at":document.observed_at, "source":document.source,
            "source_sha256":document.source_sha256, "metadata":document.metadata}


class S3FaissArtifactLoader:
    def __init__(self, s3, bucket, prefix, *, expected_source_sha256=None, expected_document_count=None, max_bytes=16_000_000):
        self.s3, self.bucket, self.prefix = s3, bucket, prefix.strip("/")
        self.expected_source_sha256 = expected_source_sha256
        self.expected_document_count = expected_document_count
        self.max_bytes = max_bytes

    def load(self, *, embedder=None):
        try:
            manifest_raw = self._read("manifest.json")
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") not in ("NoSuchKey", "404"):
                raise
            manifest_raw = self._read("faiss-manifest.json")
        manifest = json.loads(manifest_raw)
        if self.expected_source_sha256 is not None and manifest.get("source_manifest_sha256") != self.expected_source_sha256:
            raise ValueError("FAISS artifact source identity mismatch")
        if self.expected_document_count is not None and manifest.get("document_count") != self.expected_document_count:
            raise ValueError("FAISS artifact document count mismatch")
        artifact = {
            "manifest":manifest,
            "index_bytes":self._read("index.faiss"),
            "documents":json.loads(self._read("documents.json")),
        }
        return FaissEvidenceStore.from_artifact(artifact, embedder=embedder)

    def _read(self, name):
        response = self.s3.get_object(Bucket=self.bucket, Key=f"{self.prefix}/{name}")
        if response.get("ContentLength",0) > self.max_bytes:
            raise ValueError("FAISS artifact exceeds payload limit")
        raw = response["Body"].read(self.max_bytes+1)
        if len(raw)>self.max_bytes:
            raise ValueError("FAISS artifact exceeds payload limit")
        if not response.get("VersionId") or response["VersionId"] == "null":
            raise ValueError("Versioned FAISS evidence artifacts required")
        return raw


def deterministic_answer(result):
    if result["status"] != "EVIDENCE_FOUND":
        return "No matching observed evidence was found. No prediction or current-XI claim is available."
    return "Retrieved observed evidence only: " + " ".join(row["text"] for row in result["documents"])
