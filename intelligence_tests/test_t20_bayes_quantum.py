import importlib.util
import json
from pathlib import Path

import numpy as np
import pytest

from gl_engine.intelligence import t20_bayes_quantum as bq


def fixture():
    players=[{"id":f"p{i}","prior_role":bq.ROLES[i%4],
              "role":bq.ROLES[i%4],"credits":7,"side":"A" if i<11 else "B",
              "source":"synthetic engineering test"} for i in range(22)]
    return {"gender":"male","match_date":"2026-12-21","sample_model":bq.SAMPLE_MODEL,
            "research_only":True,"players":players,
            "player_samples":[list(range(22)) for _ in range(40)],
            "team_totals":[[0,150] for _ in range(40)],
            "wickets":[[10,0] for _ in range(40)]}


def rules():
    return {"credit_budget":100,"exact_credits":77,"max_per_side":7,
            "role_limits":{role:[0,11] for role in bq.ROLES},
            "captain_multiplier":2,"vice_multiplier":1.5,"source":"synthetic engineering test"}


def test_snapshot_and_posterior():
    obj=fixture()
    report=bq.evaluate(obj)
    states=bq.artifact()["bayes"]["male"]["players"]["states"]
    assert report["players"][0]["raw_mean"]==0
    assert report["players"][0]["posterior_mean"]==pytest.approx(states["WK"]["mean"])
    assert report["players"][0]["nominal_80_interval"][0]<report["players"][0]["posterior_mean"]
    assert report["team_totals"][0]["nominal_80_interval"][0]>=0
    assert report["wickets"][0]["posterior_mean"]==10
    assert report["rank_probability"] is None
    assert not report["active_player_model_modified"]
    assert bq.evidence()["source"]["artifact_sha256"]==bq.ARTIFACT_DIGEST


@pytest.mark.parametrize("changes",[{"research_only":False},{"sample_model":"PRODUCTION"},
    {"match_date":"2025-12-31"},{"gender":"unknown"},{"player_samples":[[0]*22]},
    {"qaoa_probe":1}])
def test_invalid_inputs(changes):
    with pytest.raises(ValueError):
        bq.evaluate(dict(fixture(),**changes))


def test_distinct_ids_and_numeric_data():
    obj=fixture()
    obj["players"][1]["id"]=obj["players"][0]["id"]
    with pytest.raises(ValueError,match="Distinct"):
        bq.evaluate(obj)
    obj=fixture()
    obj["player_samples"][0][0]=True
    with pytest.raises(ValueError):
        bq.evaluate(obj)


def test_exact_constrained_qubo_and_conditional_cvc():
    report=bq._exact_qubo(fixture()["players"],rules(),np.arange(22,dtype=float),np.zeros((22,22)))
    assert report["combinations_examined"]==705432
    assert report["credits"]==77
    assert set(report["player_ids"])=={f"p{i}" for i in [7,8,9,10,15,16,17,18,19,20,21]}
    assert report["captain_id"]=="p21" and report["vice_captain_id"]=="p20"
    assert report["rank_probability"] is None
    assert "NOT_JOINT_GLOBAL_OPTIMUM" in report["captain_vice_search"]


def test_qaoa_reduced_statevector():
    report=bq._qaoa_probe(np.arange(22,dtype=float),np.eye(22))
    assert report["feasible_combinations"]==70
    assert 0<=report["optimal_probability"]<=report["feasible_probability"]<=1+1e-12
    assert not report["quantum_hardware"]
    assert not report["platform_constraints_checked"]


def test_handler_requires_owner_and_calls_runtime(monkeypatch):
    monkeypatch.setenv("DATA_BUCKET","test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA","a"*64)
    monkeypatch.setattr("boto3.client",lambda service: object())
    spec=importlib.util.spec_from_file_location("bayes_handler_test",
        Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    h=importlib.util.module_from_spec(spec);spec.loader.exec_module(h)
    event={"httpMethod":"POST","pathParameters":{"proxy":"t20/bayes-quantum"},
           "body":json.dumps(fixture())}
    assert h.handler(event,None)["statusCode"]==403
    monkeypatch.setattr(h.research_records,"owner_from_event",lambda e:"test-owner")
    good=h.handler(event,None)
    assert good["statusCode"]==200
    assert json.loads(good["body"])["rank_probability"] is None
    assert h.handler(dict(event,httpMethod="GET"),None)["statusCode"]==200
    assert h.handler(dict(event,httpMethod="DELETE"),None)["statusCode"]==405
