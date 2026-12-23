"""Evaluate retrieval relevance, citations and temporal evidence constraints."""
from dataclasses import dataclass
from datetime import datetime
import math
import re


def _time(value):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("A timezone-aware evidence cutoff is required")
    return parsed


@dataclass(frozen=True)
class QueryCase:
    """One independently labeled retrieval query and its admissible documents."""

    query_id: str
    text: str
    player_id: str | None
    expected_keys: tuple[str, ...]
    expected_source_sha256: str
    before: str

    def __post_init__(self):
        if not self.query_id.strip() or not self.text.strip():
            raise ValueError("Query ID and text are required")
        if not self.player_id and not self.text.strip():
            raise ValueError("At least one query filter is required")
        if len(set(self.expected_keys)) != len(self.expected_keys):
            raise ValueError("Expected document keys must be unique")
        if not re.fullmatch(r"[0-9a-f]{64}", self.expected_source_sha256):
            raise ValueError("Expected source SHA-256 is required")
        _time(self.before)


def evaluate_retrieval(cases, responses, *, k=5):
    """Return query- and citation-level results for actual retrieval responses.

    Only documents satisfying both the source and observation cutoff labels can
    answer a query. Their relevance is supplied by the frozen expected-key set,
    not inferred from similarity scores.
    """
    if type(k) is not int or k < 1:
        raise ValueError("k must be a positive integer")
    cases, responses = list(cases), list(responses)
    if len(cases) != len(responses):
        raise ValueError("Cases and responses must have the same length")
    if not cases:
        raise ValueError("At least one labeled query is required")

    rows = []
    for case, response in zip(cases, responses):
        documents = response.get("documents") or []
        citations = response.get("citations") or []
        if len(documents) > k or len(citations) != len(documents):
            raise ValueError("Response exceeds k or has inconsistent citations")
        by_key = {}
        for document in documents:
            key = document.get("key")
            if not isinstance(key, str) or key in by_key:
                raise ValueError("Retrieved document keys must be unique")
            by_key[key] = document
        cutoff = _time(case.before)
        cutoff_violations = 0
        unsupported = 0
        for citation in citations:
            key = citation.get("key")
            document = by_key.get(key)
            if document is None:
                raise ValueError("Citation does not match a retrieved document")
            if _time(citation["observed_at"]) >= cutoff:
                cutoff_violations += 1
            if (citation.get("source_sha256") != case.expected_source_sha256
                    or key not in case.expected_keys):
                unsupported += 1
        first_rank = None
        relevant = 0
        for rank, document in enumerate(documents, 1):
            if (document["key"] in case.expected_keys
                    and document.get("source_sha256") == case.expected_source_sha256
                    and _time(document["observed_at"]) < cutoff):
                relevant += 1
                if first_rank is None:
                    first_rank = rank
        rows.append({
            "query_id": case.query_id,
            "relevant_documents": relevant,
            "expected_documents": len(case.expected_keys),
            "first_relevant_rank": first_rank,
            "reciprocal_rank": 0.0 if first_rank is None else 1.0 / first_rank,
            "correct_citations": len(citations) - unsupported,
            "citations": len(citations),
            "cutoff_violations": cutoff_violations,
            "unsupported_citations": unsupported,
            "expected_no_evidence": not case.expected_keys,
            "returned_no_evidence": response.get("status") == "NO_EVIDENCE",
        })

    total_citations = sum(row["citations"] for row in rows)
    expected_empty = [row for row in rows if row["expected_no_evidence"]]
    return {
        "schema": "disha.retrieval-evaluation.v1",
        "queries": len(rows), "k": k,
        "recall_at_k": sum(row["relevant_documents"] for row in rows)
                       / sum(row["expected_documents"] for row in rows),
        "mrr": math.fsum(row["reciprocal_rank"] for row in rows) / len(rows),
        "citation_correctness": (sum(row["correct_citations"] for row in rows) / total_citations
                                  if total_citations else 1.0),
        "no_evidence_precision": (sum(row["returned_no_evidence"] for row in expected_empty) / len(expected_empty)
                                   if expected_empty else None),
        "cutoff_violations": sum(row["cutoff_violations"] for row in rows),
        "unsupported_citations": sum(row["unsupported_citations"] for row in rows),
        "rows": rows,
    }
