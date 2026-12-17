import importlib.util
import json
from pathlib import Path

import pytest


def test_handler_uses_format_suffix_and_registry_prefix(monkeypatch):
    class Store:
        def download_file(self, bucket, key, filename):
            downloads.append((key, Path(filename).name))

    downloads = []
    monkeypatch.setenv("MODEL_INVENTORY_KEY", "inventory.json")
    spec = importlib.util.spec_from_file_location("handler_format_test", Path(__file__).resolve().parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setenv("DATA_BUCKET", "bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setattr("boto3.client", lambda service: Store())
    spec.loader.exec_module(module)
    fixture = {"match_id": "test", "match_date": "2026-12-15", "gender": "male", "format": "ODI",
               "source": "test", "xi_confirmed": True, "batting_first_confirmed": True,
               "team_a": [{"id": str(i), "name": f"P{i}"} for i in range(11)],
               "team_b": [{"id": str(i), "name": f"P{i}"} for i in range(11, 22)]}
    monkeypatch.setattr(module, "load_model", lambda path: type("Model", (), {"artifact": {"archive_sha256": "b" * 64}})())
    monkeypatch.setattr(module, "load_evidence", lambda path: type("Evidence", (), {"data": {"archive_sha256": "c" * 64}})())
    monkeypatch.setattr(module, "manifest", lambda gender, fmt: {"model": {"archive_sha256": "b" * 64, "as_of": "2020-01-01"},
        "evidence": {"archive_sha256": "c" * 64}})
    monkeypatch.setattr(module, "binding", lambda gender, fmt: ("male_ODI", "registry/male/ODI", module.manifest(gender, fmt)))
    monkeypatch.setattr(module, "analyze_fixture", lambda *args, **kwargs: {"research_only": True, "players": []})
    monkeypatch.setattr(module.research_records, "save", lambda *args, **kwargs: {"record_id": "test"})
    monkeypatch.setattr(module.research_records, "owner_from_event", lambda event: "owner")
    response = module.handler({"httpMethod": "POST", "pathParameters": {"proxy": "analyze"},
        "body": json.dumps({"fixture": fixture, "simulations": 2, "seed": 42, "research_only": True})}, None)
    assert response["statusCode"] == 200
    assert downloads == [("registry/male/ODI/model.json", "male-ODI.json"),
                         ("registry/male/ODI/evidence.json", "male-ODI-evidence.json")]


def test_saved_matchday_joint_endpoint_is_owner_bound(monkeypatch):
    import numpy as np
    from gl_engine.intelligence import research_records
    monkeypatch.setenv("DATA_BUCKET","test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA","a"*64)
    monkeypatch.setattr("boto3.client",lambda service: object())
    spec=importlib.util.spec_from_file_location("handler_joint_test",Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    owner="00000000-0000-0000-0000-000000000001"
    ids=[str(i) for i in range(22)]
    roles=("WK","BAT","AR","BOWL")
    pool=[dict(id=pid,name=pid,side="A" if i<11 else "B",role=roles[i%4],
               credits=8,ownership=25.,captain_ownership=5.,vice_ownership=3.,
               eligible=i in (*range(6),*range(11,16)),source="unit") for i,pid in enumerate(ids)]
    rules=dict(source="unit",credit_budget=100,exact_credit_targets=[88],
               max_per_side=7,role_limits={r:[1,5] for r in roles},
               captain_multiplier=2,vice_multiplier=1.5)
    samples=np.random.default_rng(9).normal(size=(30,22)).tolist()
    report=dict(research_only=True,format="ODI",competition="ODI",n_sims=30,audited_innings=60,
                player_ids=ids,players=[{k:p[k] for k in ("id","name","side","role")} for p in pool],joint_samples=samples)
    saved=[]
    def load(s3,bucket,user,record_id):
        assert user==owner and record_id=="analysis"
        return {"kind":"analysis","match_id":"fixture","report":report}
    def save(s3,bucket,user,kind,match_id,request,output,**kw):
        assert user==owner and kind=="team" and kw["forecast_id"]=="analysis"
        saved.append(output.copy())
        return {"record_id":"team"}
    monkeypatch.setattr(research_records,"load",load)
    monkeypatch.setattr(research_records,"save",save)
    event={"httpMethod":"POST","pathParameters":{"proxy":"lineup"},
           "body":json.dumps(dict(analysis_id="analysis",mode="GL_JOINT",pool=pool,rules=rules))}
    assert module.handler(event,None)["statusCode"]==403
    event["requestContext"]={"authorizer":{"claims":{"sub":owner}}}
    out=module.handler(event,None)
    assert out["statusCode"]==200, out
    body=json.loads(out["body"])
    assert body["credits"]==88 and body["constraints_verified"] and body["storage"]["record_id"]=="team"
    assert body["full_fantasy_calibrated"] is False and len(saved)==1
    report["audited_innings"]=0
    assert module.handler(event,None)["statusCode"]==400
    assert len(saved)==1


def test_registry_binding_resolves_once_and_normalizes_it20(monkeypatch):
    from types import SimpleNamespace
    monkeypatch.setenv("DATA_BUCKET","test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA","a"*64)
    monkeypatch.setenv("MODEL_INVENTORY_KEY","inventory.json")
    monkeypatch.setattr("boto3.client",lambda service: object())
    spec=importlib.util.spec_from_file_location("handler_binding_test",Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    calls=[]
    def resolve(s3,bucket,key,*,gender,match_format,source_sha256):
        calls.append((gender,match_format,key))
        return SimpleNamespace(cohort=gender+"_"+match_format,prefix="registry/"+match_format,manifest={"model":{}})
    monkeypatch.setattr(module.model_inventory,"resolve_prefix",resolve)
    assert module.binding("male","IT20")[:2]==("male_T20","registry/T20")
    assert module.binding("female","ODI")[:2]==("female_ODI","registry/ODI")
    assert calls==[("male","T20","inventory.json"),("female","ODI","inventory.json")]
    with pytest.raises(ValueError,match="format"):
        module.binding("male","TEST")
