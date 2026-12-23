"""Bounded worker bridge for expanded MiniLM FAISS evidence retrieval."""
from __future__ import annotations

import os

import requests


def query_expanded(question, *, player_id=None, cohort, before=None, limit=5, timeout=12):
    """Call the isolated embedding worker; never substitute a different embedder."""
    endpoint = os.environ.get("EXPANDED_RAG_WORKER_URL")
    if not endpoint or not endpoint.startswith("https://"):
        raise RuntimeError("Expanded RAG worker is not configured")
    if cohort not in {"all-t20-male", "all-t20-female", "all-odi-male", "all-odi-female"}:
        raise ValueError("Unknown expanded evidence cohort")
    payload = {"question": question, "player_id": player_id, "cohort": cohort,
               "before": before, "limit": limit}
    response = requests.post(endpoint, json=payload, timeout=timeout)
    response.raise_for_status()
    result = response.json()
    if result.get("embedding_model") != "sentence-transformers/all-MiniLM-L6-v2":
        raise RuntimeError("Expanded RAG embedding backend mismatch")
    return result
