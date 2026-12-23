"""Acceptance tests for frozen evidence-retrieval evaluation."""
import pytest

from gl_engine.intelligence.evidence_index import EvidenceDocument
from gl_engine.intelligence.faiss_rag import FaissEvidenceStore
from gl_engine.intelligence.retrieval_evaluation import (
    QueryCase,
    evaluate_retrieval,
)


def test_recall_mrr_and_citations_use_expected_documents_and_source_cutoffs():
    cases = [
        QueryCase(
            query_id="q-old", text="player history", player_id="p1",
            expected_keys=("doc:old",), expected_source_sha256="a" * 64,
            before="2025-01-01T00:00:00Z",
        ),
        QueryCase(
            query_id="q-unknown", text="unrecorded player", player_id="missing",
            expected_keys=(), expected_source_sha256="a" * 64,
            before="2025-01-01T00:00:00Z",
        ),
    ]
    responses = [
        {
            "status": "EVIDENCE_FOUND",
            "documents": [
                {"key": "doc:new", "observed_at": "2025-02-01T00:00:00Z", "source_sha256": "a" * 64},
                {"key": "doc:old", "observed_at": "2024-01-01T00:00:00Z", "source_sha256": "a" * 64},
                {"key": "doc:wrong", "observed_at": "2024-01-01T00:00:00Z", "source_sha256": "b" * 64},
            ],
            "citations": [
                {"key": "doc:new", "source": "archive", "observed_at": "2025-02-01T00:00:00Z", "source_sha256": "a" * 64},
                {"key": "doc:old", "source": "archive", "observed_at": "2024-01-01T00:00:00Z", "source_sha256": "a" * 64},
                {"key": "doc:wrong", "source": "archive", "observed_at": "2024-01-01T00:00:00Z", "source_sha256": "b" * 64},
            ],
        },
        {"status": "NO_EVIDENCE", "documents": [], "citations": []},
    ]

    report = evaluate_retrieval(cases, responses, k=3)

    # The sole expected document is second; later and wrong-source hits do not count.
    assert report["queries"] == 2
    assert report["recall_at_k"] == pytest.approx(1.0)
    # No expected document exists for q-unknown, so its reciprocal rank is zero.
    assert report["mrr"] == pytest.approx(0.25)
    assert report["citation_correctness"] == pytest.approx(1 / 3)
    assert report["cutoff_violations"] == 1
    # The future-dated doc is not relevant to this cutoff, and the third has the wrong source.
    assert report["unsupported_citations"] == 2
    assert report["no_evidence_precision"] == 1.0
    assert report["rows"][0]["first_relevant_rank"] == 2


def test_retrieval_benchmark_is_deterministic_and_rejects_bad_labels():
    with pytest.raises(ValueError, match="timezone"):
        QueryCase(
            query_id="bad-time", text="history", player_id=None,
            expected_keys=("doc",), expected_source_sha256="a" * 64,
            before="2025-01-01",
        )
    with pytest.raises(ValueError, match="source SHA"):
        QueryCase(
            query_id="no-source", text="history", player_id=None,
            expected_keys=("doc",), expected_source_sha256="invalid",
            before="2025-01-01T00:00:00Z",
        )
    case = QueryCase(
        query_id="exact", text="history", player_id="p1", expected_keys=("doc",),
        expected_source_sha256="a" * 64, before="2025-01-01T00:00:00Z",
    )
    with pytest.raises(ValueError, match="same length"):
        evaluate_retrieval([case], [], k=1)
    with pytest.raises(ValueError, match="k"):
        evaluate_retrieval([case], [], k=0)


def test_real_faiss_benchmark_excludes_future_evidence():
    documents = [
        EvidenceDocument(
            key="bbl:player:p1", player_id="p1", text="alpha history",
            observed_at="2024-01-01T00:00:00Z", source="archive", source_sha256="a" * 64,
        ),
        EvidenceDocument(
            key="bbl:player:p2", player_id="p2", text="alpha later history",
            observed_at="2025-01-02T00:00:00Z", source="archive", source_sha256="a" * 64,
        ),
    ]

    class Embedder:
        model_id = "test"
        dimensions = 2

        def embed(self, text):
            return [1.0, 0.0]

    store = FaissEvidenceStore.build(documents, Embedder())
    case = QueryCase(
        query_id="old-only", text="alpha history", player_id=None,
        expected_keys=("bbl:player:p1",), expected_source_sha256="a" * 64,
        before="2025-01-01T00:00:00Z",
    )
    report = evaluate_retrieval([case], [store.query(case.text, limit=2)], k=2)
    assert report["recall_at_k"] == 1.0
    assert report["cutoff_violations"] == 1
    assert report["rows"][0]["first_relevant_rank"] == 2


def test_real_faiss_filters_cohort_and_cutoff_before_similarity():
    documents = [
        EvidenceDocument(
            key="t20:player:p1", player_id="p1", text="alpha history",
            observed_at="2024-01-01T00:00:00Z", source="archive", source_sha256="a" * 64,
            metadata={"cohort": "all-t20-male"},
        ),
        EvidenceDocument(
            key="odi:player:p1", player_id="p1", text="alpha history",
            observed_at="2024-01-01T00:00:00Z", source="archive", source_sha256="a" * 64,
            metadata={"cohort": "all-odi-male"},
        ),
        EvidenceDocument(
            key="t20:player:p2", player_id="p2", text="alpha future",
            observed_at="2025-02-01T00:00:00Z", source="archive", source_sha256="a" * 64,
            metadata={"cohort": "all-t20-male"},
        ),
    ]

    class Embedder:
        model_id = "test"
        dimensions = 2

        def embed(self, text):
            return [1.0, 0.0]

    store = FaissEvidenceStore.build(documents, Embedder())
    result = store.query("alpha", player_id="p1", cohort="all-t20-male")
    assert [d["key"] for d in result["documents"]] == ["t20:player:p1"]
    result = store.query("alpha", cohort="all-t20-male", before="2025-01-01T00:00:00Z")
    assert [d["key"] for d in result["documents"]] == ["t20:player:p1"]
    with pytest.raises(ValueError, match="timezone"):
        store.query("alpha", before="2025-01-01")
