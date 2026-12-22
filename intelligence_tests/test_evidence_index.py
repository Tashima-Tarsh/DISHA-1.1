"""Evidence retrieval is bounded, cited and identity-aware."""
import pytest

from gl_engine.intelligence.evidence_index import EvidenceIndex, EvidenceDocument


def documents():
    return [
        EvidenceDocument(
            key="player:alpha", player_id="alpha", text="Alpha has 80 runs in recent matches",
            observed_at="2026-12-01T00:00:00Z", source="test-source", source_sha256="a"*64,
            metadata={"role":"BAT","format":"T20"}),
        EvidenceDocument(
            key="player:beta", player_id="beta", text="Beta bowls in the death overs",
            observed_at="2026-12-02T00:00:00Z", source="test-source", source_sha256="b"*64,
            metadata={"role":"BOWL","format":"T20"}),
    ]


def test_exact_identity_returns_cited_document_without_llm_guessing():
    result = EvidenceIndex(documents()).query(player_id="alpha")
    assert result["status"] == "EVIDENCE_FOUND"
    assert result["documents"][0]["player_id"] == "alpha"
    assert result["documents"][0]["source_sha256"] == "a"*64
    assert result["llm_used"] is False


def test_keyword_search_returns_ordered_bounded_results_and_citations():
    result = EvidenceIndex(documents()).query(text="death overs", limit=1)
    assert result["documents"][0]["player_id"] == "beta"
    assert result["citations"][0]["source_sha256"] == "b"*64


def test_missing_or_ambiguous_evidence_fails_closed():
    index = EvidenceIndex(documents())
    assert index.query(player_id="unknown")["status"] == "NO_EVIDENCE"
    assert index.query(text="alpha")["status"] == "EVIDENCE_FOUND"
    with pytest.raises(ValueError, match="limit"):
        index.query(text="runs", limit=0)


def test_invalid_documents_are_rejected():
    with pytest.raises(ValueError):
        EvidenceDocument(key="bad", player_id="bad", text="x", observed_at="not-date", source="test", source_sha256="short", metadata={})


def test_metadata_cannot_override_canonical_identity_or_provenance():
    document = EvidenceDocument(
        key="player:alpha", player_id="alpha", text="actual evidence",
        observed_at="2026-12-01T00:00:00Z", source="source", source_sha256="a"*64,
        metadata={"player_id":"beta", "source_sha256":"b"*64, "observed_at":"fake"},
    )
    result = EvidenceIndex([document]).query(player_id="alpha")
    assert result["documents"][0]["player_id"] == "alpha"
    assert result["documents"][0]["source_sha256"] == "a"*64
    assert result["documents"][0]["observed_at"] == "2026-12-01T00:00:00Z"
    assert result["citations"][0]["source_sha256"] == "a"*64


def test_rewriter_is_not_called_when_no_evidence_exists():
    called = []
    index = EvidenceIndex([], rewriter=lambda question, documents: called.append(documents) or "unsupported")
    result = index.query(text="runs", approved_rewrite=True)
    assert result["status"] == "NO_EVIDENCE"
    assert result["llm_used"] is False
    assert called == []


def test_index_supports_optional_approved_evidence_rewrite_without_replacing_citations():
    index = EvidenceIndex(documents(), rewriter=lambda question, documents: "Only supplied evidence rewritten")
    result = index.query(text="runs", approved_rewrite=True)
    assert result["answer"] == "Only supplied evidence rewritten"
    assert result["llm_used"] is True
    assert result["citations"][0]["source_sha256"] == "a"*64
