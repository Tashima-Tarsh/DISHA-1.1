#!/usr/bin/env python3
"""Build a versioned, checksum-bound FAISS index from immutable BBL evidence."""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import boto3

from gl_engine.intelligence.faiss_rag import BedrockTitanEmbedder, FaissEvidenceStore, documents_from_bbl_players


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bucket",default="disha-cricket-evidence-foundation-archive-wcey2ak5ftu1")
    parser.add_argument("--evidence-prefix",default="gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v2")
    parser.add_argument("--output-prefix",default="rag/v1/bbl-players")
    parser.add_argument("--region",default="ap-southeast-2")
    args=parser.parse_args()
    s3=boto3.client("s3",region_name=args.region)
    manifest_raw=s3.get_object(Bucket=args.bucket,Key=args.evidence_prefix+"/manifest.json")["Body"].read()
    manifest=json.loads(manifest_raw)
    if manifest.get("schema_version")!="disha.bbl.manifest.v1":raise ValueError("Invalid evidence manifest")
    source_sha=hashlib.sha256(manifest_raw).hexdigest()
    raw=s3.get_object(Bucket=args.bucket,Key=args.evidence_prefix+"/players.json")["Body"].read()
    if hashlib.sha256(raw).hexdigest()!=manifest["artifact_sha256"]["players.json"]:raise ValueError("Source checksum mismatch")
    documents=documents_from_bbl_players(json.loads(raw),source_manifest_sha256=source_sha,
                                        source_archive_sha256=manifest["source"]["archive_sha256"])
    embedder=BedrockTitanEmbedder(boto3.client("bedrock-runtime",region_name=args.region))
    checkpoint=Path(f"/tmp/opencode/disha-faiss-embedding-{source_sha}-{embedder.dimensions}.json")
    cached=json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
    if cached.get("model_id") not in (None,embedder.model_id) or cached.get("dimensions") not in (None,embedder.dimensions):
        raise ValueError("Embedding checkpoint model mismatch")
    def cache_key(document):
        payload={"key":document.key,"text_sha256":hashlib.sha256(document.text.encode()).hexdigest(),
                 "source_sha256":document.source_sha256,"model_id":embedder.model_id,"dimensions":embedder.dimensions}
        return hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
    vectors={}
    for start in range(0,len(documents),20):
        batch=documents[start:start+20]
        pending=[document for document in batch if cache_key(document) not in cached.get("vectors",{})]
        if pending:
            embedded=embedder.embed_batch([document.text for document in pending])
            cached.update(model_id=embedder.model_id,dimensions=embedder.dimensions)
            cached.setdefault("vectors",{}).update({cache_key(document):vector for document,vector in zip(pending,embedded)})
            checkpoint.write_text(json.dumps(cached))
        vectors.update({document.key:cached["vectors"][cache_key(document)] for document in batch})
        print(json.dumps({"embedded":len(vectors),"total":len(documents)}),flush=True)
    store=FaissEvidenceStore.from_vectors(documents,embedder,[vectors[document.key] for document in documents])
    store=FaissEvidenceStore.from_vectors(documents,embedder,vectors)
    artifact=store.to_artifact()
    output_manifest=artifact["manifest"]
    output_manifest.update(source_archive_sha256=manifest["source"]["archive_sha256"],
                    source_bbl_manifest_sha256=source_sha,generated_at=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                    generation="OBSERVED_AGGREGATE_EVIDENCE_NOT_PREDICTIVE_CERTIFICATION")
    prefix=args.output_prefix+"/"+source_sha
    payloads={"index.faiss":artifact["index_bytes"],
              "documents.json":json.dumps(artifact["documents"],sort_keys=True,separators=(",",":"),allow_nan=False).encode(),
              "manifest.json":json.dumps(output_manifest,indent=2,allow_nan=False).encode()}
    for name,body in payloads.items():
        s3.put_object(Bucket=args.bucket,Key=prefix+"/"+name,Body=body,ServerSideEncryption="AES256",
                      ContentType="application/octet-stream" if name.endswith("faiss") else "application/json",IfNoneMatch="*")
    report={"status":"FAISS_EVIDENCE_INDEX_BUILT","prefix":prefix,"documents":len(documents),
            "embedding_model":embedder.model_id,"dimensions":embedder.dimensions,
            "source_manifest_sha256":source_sha,"actual_prediction_certified":False}
    print(json.dumps(report,indent=2))


if __name__=="__main__":main()
