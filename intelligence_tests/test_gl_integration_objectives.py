"""P0 integration regressions: ownership policy and actual rank objectives."""
import json
from pathlib import Path

import numpy as np
import pytest

from gl_engine.intelligence.generated_contest import generate_fields
from gl_engine.intelligence.bbl_gl_joint import optimize_joint


def fixture():
    ids = [f"p{i}" for i in range(22)]
    pool = [dict(id=pid, name=pid, side="A" if i < 11 else "B", role=("WK", "BAT", "AR", "BOWL")[i % 4],
                 credits=8., ownership=50., captain_ownership=5., vice_ownership=3.,
                 eligible=i in (*range(7), *range(11, 17)), source="synthetic integration test")
            for i, pid in enumerate(ids)]
    rules = dict(source="synthetic integration rules", credit_budget=100, max_per_side=7,
                 role_limits={role: [1, 5] for role in ("WK", "BAT", "AR", "BOWL")},
                 captain_multiplier=2, vice_multiplier=1.5)
    return ids, pool, rules


def test_generated_field_missing_ownership_is_explicit_assumption_not_zero():
    ids, pool, rules = fixture()
    for pid in ("p0", "p1"):
        next(p for p in pool if p["id"] == pid)["captain_ownership"] = None
        next(p for p in pool if p["id"] == pid)["vice_ownership"] = None
    default, _, _, _ = generate_fields(pool, rules, {"spots": 10, "seed": 1})
    assert default.ownership_assumptions["status"] == "UNKNOWN_OWNERSHIP_ASSUMPTIONS"
    with pytest.raises(ValueError, match="ownership"):
        generate_fields(pool, rules, {"spots": 10, "seed": 1, "allow_missing_ownership": False})
    first, second, _, _ = generate_fields(pool, rules, {"spots": 10, "seed": 1,
                                                         "allow_missing_ownership": True})
    assert len(first.rosters) == len(second.rosters) == 9
    assert first.ownership_assumptions["status"] == "UNKNOWN_OWNERSHIP_ASSUMPTIONS"
    assert first.ownership_assumptions["missing_fields"] == [
        {"id": "p0", "field": "captain_ownership"}, {"id": "p0", "field": "vice_ownership"},
        {"id": "p1", "field": "captain_ownership"}, {"id": "p1", "field": "vice_ownership"}]
    assert first.summary(pool)["rank_probability_calibrated"] is False


def test_top_003_objective_drives_shortlist_ranking():
    ids, pool, rules = fixture()
    draws = np.random.default_rng(42).normal(35, 12, (48, 22))
    first = optimize_joint(draws, ids, pool, rules, shortlist=8, credit_policy="EXPLICIT",
                           contest_simulation={"spots": 1000, "seed": 7}, objective="top_5")
    tail = optimize_joint(draws, ids, pool, rules, shortlist=8, credit_policy="EXPLICIT",
                          contest_simulation={"spots": 1000, "seed": 7}, objective="top_003_percent")
    assert first["objective_metadata"]["selected_objective"] == "top_5"
    assert tail["objective_metadata"]["selected_objective"] == "top_003_percent"
    assert tail["modeled_rank_estimate"]["top_003_percent_frequency"] >= 0
    assert tail["selection_objective"] >= 0
    assert tail["objective_metadata"]["rank_band"] == "top_003_percent"
    assert tail["objective_metadata"]["cutoff"] == 1


def test_cloud_forwards_missing_ownership_and_objective(monkeypatch):
    import importlib.util
    from gl_engine.intelligence import research_records
    monkeypatch.setenv("DATA_BUCKET", "test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setattr("boto3.client", lambda service: object())
    spec = importlib.util.spec_from_file_location("handler_gl_objectives_test",
        Path(__file__).resolve().parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    ids, pool, rules = fixture()
    for player in pool:
        player["eligible"] = True
    for pid in ("p0", "p1"):
        next(p for p in pool if p["id"] == pid)["captain_ownership"] = None
        next(p for p in pool if p["id"] == pid)["vice_ownership"] = None
    report = dict(research_only=True, format="T20", n_sims=48, audited_innings=96,
                  player_ids=ids, players=[{key: p[key] for key in ("id", "name", "side", "role")} for p in pool],
                  joint_samples=np.random.default_rng(8).normal(35, 12, (48, 22)).tolist())
    monkeypatch.setattr(research_records, "load", lambda *args: {"kind": "analysis", "match_id": "fixture", "report": report})
    saved = []
    monkeypatch.setattr(research_records, "save", lambda s3, bucket, owner, kind, match_id, request, output, **kw:
                        saved.append(output) or {"record_id": "team"})
    event = {"httpMethod": "POST", "pathParameters": {"proxy": "lineup"},
             "requestContext": {"authorizer": {"claims": {"sub": "00000000-0000-0000-0000-000000000001"}}},
             "body": json.dumps(dict(analysis_id="analysis", mode="GL_JOINT", pool=pool, rules=rules,
                                     allow_missing_ownership=True, objective="top_003_percent",
                                     include_hidden_gems=True,
                                     contest_simulation={"spots": 1000, "seed": 7}))}
    response = module.handler(event, None)
    assert response["statusCode"] == 200, response
    body = json.loads(response["body"])
    assert body["status"] == "OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY"
    assert body["objective_metadata"]["selected_objective"] == "top_003_percent"
    assert body["modeled_rank_estimate"]["contest_spots"] == 1000
    assert body["hidden_gems"]["scenario_count"] == 16
    assert body["cvc_metrics"]["captain_id"] == body["captain"]
    assert body["cvc_metrics"]["duplicate_field_scope"] == "GENERATED_SYNTHETIC_NOT_OBSERVED"
    assert saved
