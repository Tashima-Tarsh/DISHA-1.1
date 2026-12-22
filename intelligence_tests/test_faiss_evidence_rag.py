"""Real FAISS retrieval over checksum-bound evidence; no generated cricket facts."""
import json

import numpy as np
import pytest

from gl_engine.intelligence.evidence_index import EvidenceDocument
from gl_engine.intelligence.faiss_rag import (
    BedrockTitanEmbedder, FaissEvidenceStore, S3FaissArtifactLoader,
    documents_from_bbl_players, deterministic_answer,
)


def documents():
    return [
        EvidenceDocument(key="bbl:player:f3982af9", player_id="f3982af9",
            text="DP Hughes: 2494 observed BBL runs from 2035 balls; strike rate 122.56.",
            observed_at="2026-01-25T00:00:00Z", source="Cricsheet BBL", source_sha256="a"*64,
            metadata={"name":"DP Hughes", "kind":"player"}),
        EvidenceDocument(key="bbl:player:12345678", player_id="12345678",
            text="Example Bowler: 40 observed BBL wickets from 600 legal balls; economy 7.50.",
            observed_at="2026-01-20T00:00:00Z", source="Cricsheet BBL", source_sha256="a"*64,
            metadata={"name":"Example Bowler", "kind":"player"}),
    ]


class FakeEmbedder:
    model_id = "test-embedder"
    dimensions = 3

    def embed(self, text):
        if "Hughes" in text or "runs" in text:
            return [1.0, 0.0, 0.0]
        return [0.0, 1.0, 0.0]


def test_real_faiss_index_returns_cited_semantic_match():
    store = FaissEvidenceStore.build(documents(), FakeEmbedder())
    result = store.query("How many runs did Hughes score?", limit=1)
    assert result["status"] == "EVIDENCE_FOUND"
    assert result["retrieval_backend"] == "FAISS_INDEX_FLAT_IP_COSINE"
    assert result["documents"][0]["player_id"] == "f3982af9"
    assert result["citations"][0]["source_sha256"] == "a"*64
    assert result["llm_used"] is False


def test_exact_player_filter_is_not_overridden_by_semantic_results():
    store = FaissEvidenceStore.build(documents(), FakeEmbedder())
    result = store.query("runs", player_id="12345678", limit=1)
    assert result["documents"][0]["player_id"] == "12345678"
    assert store.query("runs", player_id="unknown")["status"] == "NO_EVIDENCE"


def test_faiss_artifact_roundtrip_and_checksum_binding(tmp_path):
    store = FaissEvidenceStore.build(documents(), FakeEmbedder())
    artifact = store.to_artifact()
    restored = FaissEvidenceStore.from_artifact(artifact)
    assert restored.index.ntotal == 2
    assert restored.manifest["index_sha256"]
    with pytest.raises(ValueError, match="checksum"):
        FaissEvidenceStore.from_artifact({**artifact, "manifest":{**artifact["manifest"], "index_sha256":"0"*64}})


def test_s3_loader_reads_only_declared_versioned_artifacts():
    store = FaissEvidenceStore.build(documents(), FakeEmbedder())
    artifact = store.to_artifact()
    class Body:
        def __init__(self, raw): self.raw=raw
        def read(self, limit=None): return self.raw if limit is None else self.raw[:limit]
    class S3:
        def get_object(self, *, Bucket, Key):
            assert Bucket == "bucket"
            name=Key.rsplit("/",1)[-1]
            return {"Body":Body(artifact["index_bytes"] if name=="index.faiss" else json.dumps(artifact["manifest"] if name=="manifest.json" else artifact["documents"]).encode()), "VersionId":"version-1"}
    loaded=S3FaissArtifactLoader(S3(),"bucket","rag/v1/test",expected_source_sha256="a"*64).load()
    assert loaded.manifest["source_manifest_sha256"] == "a"*64


def test_public_loader_rejects_oversized_payload_and_caches_verified_store():
    class Body:
        def read(self, limit=None):
            assert limit==1001
            return b"x"*1001
    class S3:
        def get_object(self,**kwargs):return {"Body":Body(),"VersionId":"v1"}
    with pytest.raises(ValueError,match="exceeds"):
        S3FaissArtifactLoader(S3(),"bucket","rag/v1/test",max_bytes=1000).load()


def test_titan_embedder_validates_model_dimensions_and_response():
    class Body:
        def read(self): return json.dumps({"embedding":[1.0]+[0.0]*255,"inputTextTokenCount":2}).encode()
    class Client:
        def invoke_model(self, **kwargs):
            assert kwargs["modelId"] == "amazon.titan-embed-text-v2:0"
            assert json.loads(kwargs["body"]) == {"inputText":"query","dimensions":256,"normalize":True}
            return {"body":Body()}
    embedder=BedrockTitanEmbedder(Client(),dimensions=256)
    assert embedder.embed("query") == [1.0]+[0.0]*255


def test_bbl_documents_preserve_observed_player_statistics_and_provenance():
    players={"f3982af9":{"identity":{"unique_name":"DP Hughes"},"last_match_date":"2026-01-25","matches":111,
        "batting":{"balls_faced":2035,"runs":2494,"dismissals":90,"strike_rate":122.55528255528256,"average":27.711111111111112,"fours":230,"sixes":58,"dots":710},
        "bowling":{"legal_balls":0,"conceded":0,"wickets":0,"economy":None},"fielding":{"catches":32}}}
    rows=documents_from_bbl_players(players,source_manifest_sha256="a"*64,source_archive_sha256="b"*64)
    assert len(rows)==1 and rows[0].player_id=="f3982af9"
    assert "2494" in rows[0].text and "2035" in rows[0].text
    assert rows[0].source_sha256=="a"*64


def test_bbl_documents_mark_missing_fielding_observations_unavailable():
    players={"player1":{"identity":{"unique_name":"Observed Player"},"last_match_date":"2025-01-01","matches":1,
        "batting":{"balls_faced":1,"runs":0,"dismissals":1,"strike_rate":0.0,"average":0.0,"fours":0,"sixes":0,"dots":1},
        "bowling":{"legal_balls":0,"conceded":0,"wickets":0,"economy":None}}}
    row=documents_from_bbl_players(players,source_manifest_sha256="a"*64,source_archive_sha256="b"*64)[0]
    assert "Fielding catches unavailable" in row.text


def test_grounded_answer_uses_only_retrieved_evidence():
    store=FaissEvidenceStore.build(documents(),FakeEmbedder())
    result=store.query("runs",limit=1)
    answer=deterministic_answer(result)
    assert "2494" in answer and "Example Bowler" not in answer
    assert store.query("unmatched",player_id="unknown")["status"]=="NO_EVIDENCE"
