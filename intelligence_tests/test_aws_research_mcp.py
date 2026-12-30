import pytest
from gl_engine.aws_research_mcp import parameters
from gl_engine.external_cricket_reference import validate

def test_scope_and_canonical_id_required():
    p=parameters("career",before="2026-12-06",gender="male",format="T20",competition="International League T20",id="abcdef12")
    assert p["before"]=="2026-12-06" and p["id"]=="abcdef12"
    with pytest.raises(ValueError):
        parameters("career",before="2026-12-06",gender="male",format="T20",id="a' OR 1=1")
    with pytest.raises(ValueError):
        parameters("career",before="2026-02-30",gender="male",format="T20",id="a")
    with pytest.raises(ValueError):
        parameters("career",before="2026-12-06",gender="unknown",format="T20",id="a")
    with pytest.raises(ValueError):
        parameters("career",before="2026-12-06",gender="male",format="T20",id="a",sql="select *")

def test_external_read_only_allowlist():
    assert validate("cricket_head_to_head",{"batter":"Nicholas Pooran","bowler":"Sunil Narine","format":"t20"})["format"]=="t20"
    for tool,args in [("cricket_market_odds",{}),("cricket_live_matches",{}),("cricket_player_career",{"name":"A","contest_id":"secret"}),("cricket_phase_stats",{"name":"A","total_overs":True})]:
        with pytest.raises(ValueError):
            validate(tool,args)

def test_mcp_sdk_registration():
    pytest.importorskip("mcp")
    import asyncio,inspect
    from gl_engine.aws_research_mcp import create_server
    from mcp.client.streamable_http import streamablehttp_client
    assert "httpx_client_factory" in inspect.signature(streamablehttp_client).parameters
    tools=asyncio.run(create_server().list_tools())
    assert {t.name for t in tools} == {
        "cricket_player_career",
        "cricket_phase_stats",
        "cricket_head_to_head",
        "cricket_dismissals",
        "cricket_situational",
        "cricket_team_form",
        "cricket_gl_run_readiness",
        "cricket_calibration_status",
        "cricket_spot_size_profile",
        "cricket_audit_captain_overs",
        "cricket_audit_rank1_blueprint",
        "cricket_audit_problem_constraints",
        "cricket_select_spot_portfolio",
    }
    readiness = next(t for t in tools if t.name == "cricket_gl_run_readiness")
    assert set(readiness.inputSchema["required"]) == {"match_id", "run_id"}
    assert set(readiness.inputSchema["properties"]) == {"match_id", "run_id"}
    import json
    srv = create_server()
    cal = asyncio.run(srv.call_tool("cricket_calibration_status", {}))
    cal_payload = json.loads(cal[0].text) if isinstance(cal, list) else json.loads(cal[0][0].text)
    assert len(cal_payload["phase_calibration_cohorts"]) == 17
    ps = asyncio.run(srv.call_tool("cricket_audit_problem_constraints", {"hard_same_team_cvc": True, "rank_by_raw_mean": True}))
    ps_payload = json.loads(ps[0].text) if isinstance(ps, list) else json.loads(ps[0][0].text)
    assert ps_payload["passed"] is False and ps_payload["status"] == "BLOCKED"


def test_renewable_session_rejects_static_credentials(monkeypatch):
    pytest.importorskip("boto3")
    from gl_engine.gl_evidence_gate import configured_inspection
    monkeypatch.delenv("AWS_PROFILE", raising=False)
    monkeypatch.delenv("AWS_DEFAULT_PROFILE", raising=False)
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "test-only")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "test-only")
    monkeypatch.setenv("DISHA_CREDENTIAL_MODE", "renewable")
    result = configured_inspection("scope", "test")
    assert (result["status"], result["stage"], result["reason"]) == ("BLOCKED", "session", "PermissionError")
