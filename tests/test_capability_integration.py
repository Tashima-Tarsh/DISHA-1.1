"""Capability status and retrieval stay explicit at the API boundary."""
from fastapi.testclient import TestClient

from gl_engine.intelligence.evidence_index import EvidenceDocument, EvidenceIndex
from gl_engine.intelligence.research_analyst import ResearchAnalyst
from gl_engine.web_app import app


def test_ownership_status_is_not_mislabeled_calibrated():
    response = TestClient(app).get("/api/v1/ownership/estimation-status")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "HERO11_HISTORICAL_OWNERSHIP_MODEL_ACTIVE"
    assert body["historical_model_active"] is True
    assert body["actual_ownership_calibrated"] is False


def test_analyst_returns_cited_evidence_without_inventing_vector_backend():
    index = EvidenceIndex([EvidenceDocument(
        key="player:alpha", player_id="alpha", text="alpha observed runs",
        observed_at="2026-12-01T00:00:00Z", source="test", source_sha256="a"*64,
        metadata={"role": "BAT"},
    )])
    analyst = ResearchAnalyst(diagnostics_loader=lambda _: {}, evidence_index=index)
    result = analyst.query_evidence(player_id="alpha")
    assert result["documents"][0]["player_id"] == "alpha"
    assert result["citations"][0]["source_sha256"] == "a"*64
    assert result["llm_used"] is False
