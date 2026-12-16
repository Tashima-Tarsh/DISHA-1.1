from gl_engine.daily_pipeline import execute_fixture, checkpoint


def fixture():
    return {"date": "2026-12-14", "competition": "ILT20", "format": "T20", "home": "A", "away": "B", "venue": "V"}


def test_pipeline_requires_evidence_and_does_not_fabricate():
    assert execute_fixture({}, models={}, historical_evidence={})["status"] == "INSUFFICIENT_FIXTURE_EVIDENCE"
    ready = execute_fixture(fixture(), models={"T20": {"status": "RESEARCH_ONLY"}}, historical_evidence={"available": True})
    assert ready["status"] == "PRE_MATCH_RESEARCH_READY"
    incomplete = execute_fixture(fixture(), models={"T20": {"status": "RESEARCH_ONLY"}}, historical_evidence={"available": True}, toss={"winner": "A"}, confirmed_xi=[])
    assert incomplete["status"] == "XI_NOT_CONFIRMED"
    assert checkpoint(fixture(), ready)["state"] == ready
