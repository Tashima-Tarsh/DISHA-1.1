"""Bounded worker bridge for expanded MiniLM FAISS evidence retrieval."""
from __future__ import annotations

import os

import hashlib
import json
import time

import boto3
import requests


def _s3_query(question, *, player_id, cohort, before, limit, timeout):
    bucket = os.environ.get("EXPANDED_RAG_BUCKET", "disha11-cricket-data-prod")
    prefix = os.environ.get("EXPANDED_RAG_PREFIX", "gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/rag-query/")
    request = {"question": question, "player_id": player_id, "cohort": cohort,
               "before": before, "limit": limit}
    raw = json.dumps(request, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    identifier = hashlib.sha256(raw).hexdigest()
    s3 = boto3.client("s3", region_name=os.environ.get("AWS_REGION", "ap-southeast-2"))
    s3.put_object(Bucket=bucket, Key=prefix + "requests/" + identifier + ".json",
                  Body=raw, ContentType="application/json")
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = json.loads(s3.get_object(Bucket=bucket, Key=prefix + "results/" + identifier + ".json")["Body"].read())
            break
        except s3.exceptions.NoSuchKey:
            time.sleep(0.5)
    else:
        raise TimeoutError("Expanded RAG worker did not answer before deadline")
    if result.get("embedding_model") != "sentence-transformers/all-MiniLM-L6-v2":
        raise RuntimeError("Expanded RAG embedding backend mismatch")
    return result


def query_expanded(question, *, player_id=None, cohort, before=None, limit=5, timeout=12):
    """Call the isolated embedding worker; never substitute a different embedder."""
    endpoint = os.environ.get("EXPANDED_RAG_WORKER_URL")
    if endpoint and not endpoint.startswith("https://"):
        raise ValueError("Expanded RAG worker endpoint must use HTTPS")
    if cohort not in {"all-t20-male", "all-t20-female", "all-odi-male", "all-odi-female"}:
        raise ValueError("Unknown expanded evidence cohort")
    payload = {"question": question, "player_id": player_id, "cohort": cohort,
               "before": before, "limit": limit}
    if endpoint:
        response = requests.post(endpoint, json=payload, timeout=timeout)
        response.raise_for_status()
        result = response.json()
    else:
        result = _s3_query(question, player_id=player_id, cohort=cohort, before=before, limit=limit, timeout=timeout)
    if result.get("embedding_model") != "sentence-transformers/all-MiniLM-L6-v2":
        raise RuntimeError("Expanded RAG embedding backend mismatch")
    return result
