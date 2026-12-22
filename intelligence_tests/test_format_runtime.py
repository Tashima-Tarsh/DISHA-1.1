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


@pytest.mark.parametrize("route", ["analyze", "matchday"])
def test_handler_forwards_lower_thresholds(monkeypatch, route):
    class Store:
        def download_file(self, bucket, key, filename):
            downloads.append((key, Path(filename).name))

    downloads=[]
    monkeypatch.setenv("DATA_BUCKET", "bucket")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setattr("boto3.client", lambda service: Store())
    module_name=f"handler_lower_tail_{route}_test"
    spec=importlib.util.spec_from_file_location(
        module_name, Path(__file__).resolve().parents[1] / "infra/aws/research_runtime_handler.py")
    module=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    players=[{"id":str(i), "name":f"P{i}", **({"role":"BAT"} if route=="matchday" else {})}
             for i in range(11)]
    opponents=[{"id":str(i+11), "name":f"P{i+11}", **({"role":"BOWL"} if route=="matchday" else {})}
               for i in range(11)]
    fixture={"match_id":"test", "match_date":"2026-12-15", "gender":"male", "format":"T20",
             "source":"test", "xi_confirmed":True, "batting_first_confirmed":True,
             "team_a":players, "team_b":opponents}
    manifest={"model":{"archive_sha256":"b"*64,"as_of":"2020-01-01"},
              "evidence":{"archive_sha256":"c"*64}}
    monkeypatch.setattr(module, "binding", lambda gender, fmt:("male_T20", "registry/male/T20", manifest))
    monkeypatch.setattr(module, "load_model", lambda path:type("Model", (), {
        "artifact":{"archive_sha256":"b"*64}, "match_format":"T20", "contextual":False})())
    monkeypatch.setattr(module, "load_evidence", lambda path:type("Evidence", (), {
        "data":{"gender":"male", "version":"test", "as_of":"2020-01-01", "matches":1,
                "archive_sha256":"c"*64, "registry_sha256":"d"*64}, "match_format":"T20"})())
    import numpy as np
    from gl_engine.intelligence.joint_statistics import joint_pair_report
    captured={}
    def analyze(fixture_input, **kwargs):
        captured.update(kwargs)
        ids=[player.id for player in fixture_input.team_a+fixture_input.team_b]
        joint_pair_report(ids, np.zeros((2,22)),
                          lower_thresholds=kwargs.get("lower_thresholds"))
        return {"research_only":True, "players":[]}
    monkeypatch.setattr(module, "analyze_fixture", analyze)
    monkeypatch.setattr(module.research_records, "owner_from_event", lambda event:None)
    monkeypatch.setattr(module.research_records, "save", lambda *args, **kwargs:{"record_id":"test"})
    lower_thresholds={str(i):float(i) for i in range(22)}
    payload={"fixture":fixture, "simulations":2, "seed":42, "research_only":True,
             "lower_thresholds":lower_thresholds}
    if route=="matchday":
        payload["competition"]="BBL"
    response=module.handler({"httpMethod":"POST", "pathParameters":{"proxy":route},
                             "body":json.dumps(payload)}, None)
    assert response["statusCode"]==200, response
    assert captured["lower_thresholds"]==lower_thresholds
    payload["lower_thresholds"]={"unknown":0}
    invalid=module.handler({"httpMethod":"POST", "pathParameters":{"proxy":route},
                            "body":json.dumps(payload)}, None)
    assert invalid["statusCode"]==400
    expected_downloads=[("registry/male/T20/model.json","male.json"),
                        ("registry/male/T20/evidence.json","male-evidence.json")]
    assert downloads==expected_downloads*2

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
        return {"kind":"analysis","match_id":"fixture","report":report,"recorded_at":"2026-12-18T10:00:00Z"}
    def save(s3,bucket,user,kind,match_id,request,output,**kw):
        assert user==owner and kind=="team" and kw["forecast_id"]=="analysis"
        saved.append(output.copy())
        return {"record_id":"team"}
    monkeypatch.setattr(research_records,"load",load)
    monkeypatch.setattr(research_records,"save",save)
    event={"httpMethod":"POST","pathParameters":{"proxy":"lineup"},
           "body":json.dumps(dict(analysis_id="analysis",mode="GL_JOINT",pool=pool,rules=rules))}
    event["requestContext"]={"authorizer":{"claims":{"sub":owner}}}
    out=module.handler(event,None)
    assert out["statusCode"]==200, out
    body=json.loads(out["body"])
    assert body["credits"]==88 and body["constraints_verified"] and body["storage"]["record_id"]=="team"
    assert body["full_fantasy_calibrated"] is False and len(saved)==1
    report["audited_innings"]=0
    assert module.handler(event,None)["statusCode"]==400
    assert len(saved)==1


def test_saved_bbl_joint_endpoint_preserves_replacement_eligibility(monkeypatch):
    import numpy as np
    from gl_engine.intelligence import research_records
    monkeypatch.setenv("DATA_BUCKET","test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA","a"*64)
    monkeypatch.setattr("boto3.client",lambda service: object())
    spec=importlib.util.spec_from_file_location("handler_bbl_joint_test",Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    owner="00000000-0000-0000-0000-000000000001"
    ids=[f"{i:08x}" for i in range(24)]
    pool=[dict(id=pid,name=pid,side="A" if i<12 else "B",role=("WK","BAT","AR","BOWL")[i%4],
               credits=7.5 if i%12!=0 else 8,ownership=25.,captain_ownership=5.,vice_ownership=3.,eligible=True,
               source="synthetic structural evidence") for i,pid in enumerate(ids)]
    for i in [4,5,6,7,8,9,10,11,16,17,18,19,20,21,22,23]:
        if len([p for p in pool if p["eligible"] and p["side"]==pool[i]["side"]])>6:
            pool[i]["eligible"]=False
    report=dict(research_only=True,format="T20",competition="Big Bash League",
                status="BBL_UNIFIED_RESEARCH_NOT_CERTIFIED",n_sims=48,audited_innings=96,
                player_ids=ids,players=[{k:p[k] for k in ("id","name","side","role")} for p in pool],joint_samples=np.random.default_rng(19).normal(35,12,(48,24)).tolist())
    monkeypatch.setattr(research_records,"load",lambda *args:{"kind":"analysis","match_id":"fixture","report":report})
    saved=[]
    monkeypatch.setattr(research_records,"save",lambda s3,bucket,user,kind,match_id,request,output,**kw:
        saved.append(output) or {"record_id":"team"})
    event={"httpMethod":"POST","pathParameters":{"proxy":"lineup"},"requestContext":{"authorizer":{"claims":{"sub":owner}}},
           "body":json.dumps(dict(analysis_id="analysis",mode="GL_JOINT",pool=pool,
               rules=dict(source="synthetic BBL rules",credit_budget=100,exact_credit_targets=[82.5,83.5],
                          max_per_side=7,role_limits={r:[1,6] for r in ("WK","BAT","AR","BOWL")})))}
    response=module.handler(event,None)
    assert response["statusCode"]==200,response
    body=json.loads(response["body"])
    assert body["constraints_verified"] and body["competition"]=="Big Bash League"
    assert len(body["players"])==11 and all(p["eligible"] for p in body["players"])
    assert body["credits"] in (82.5,83.5) and body["audited_innings"]==96
    assert body["rank_probability"] is None and len(saved)==1
    legacy=dict(report)
    legacy.pop("format");legacy.pop("competition");legacy.pop("audited_innings")
    legacy["simulation"]={"audited_innings":96}
    report.clear();report.update(legacy)
    response=module.handler(event,None)
    assert response["statusCode"]==200,response
    assert len(saved)==2
    report["audited_innings"]=0
    assert module.handler(event,None)["statusCode"]==400
    assert len(saved)==2


def test_joint_rank_estimate_requires_complete_timestamped_opponent_entries(monkeypatch):
    import numpy as np
    from gl_engine.intelligence import research_records
    monkeypatch.setenv("DATA_BUCKET","test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA","a"*64)
    monkeypatch.setattr("boto3.client",lambda service: object())
    spec=importlib.util.spec_from_file_location("handler_rank_test",Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    owner="00000000-0000-0000-0000-000000000001"
    ids=[str(i) for i in range(22)]
    pool=[dict(id=pid,name=pid,side="A" if i<11 else "B",role=("WK","BAT","AR","BOWL")[i%4],
               credits=8 if i in (*range(6),*range(11,16)) else 9,ownership=25.,captain_ownership=5.,vice_ownership=3.,
               eligible=True,source="unit") for i,pid in enumerate(ids)]
    report=dict(research_only=True,format="ODI",n_sims=24,audited_innings=48,player_ids=ids,
                players=[{k:p[k] for k in ("id","name","side","role")} for p in pool],
                joint_samples=np.tile(np.arange(22,dtype=float),(24,1)).tolist())
    monkeypatch.setattr(research_records,"load",lambda *args:{"kind":"analysis","match_id":"fixture","report":report,
        "recorded_at":"2026-12-18T10:00:00Z"})
    saved=[]
    monkeypatch.setattr(research_records,"save",lambda s3,bucket,user,kind,match_id,request,output,**kw:
        saved.append((request,output)) or {"record_id":"team"})
    chosen=sorted([p for p in pool if p["credits"]==8],key=lambda p:float(p["id"]),reverse=True)[:11]
    chosen_ids=[p["id"] for p in chosen]
    event={"httpMethod":"POST","pathParameters":{"proxy":"lineup"},"requestContext":{"authorizer":{"claims":{"sub":owner}}},
           "body":json.dumps(dict(analysis_id="analysis",mode="GL_JOINT",pool=pool,
               rules=dict(source="unit",credit_budget=100,exact_credit_targets=[88],max_per_side=7,
                          role_limits={r:[1,5] for r in ("WK","BAT","AR","BOWL")},captain_multiplier=2,vice_multiplier=1.5),
               contest_field=dict(expected_entries=2,observed_at="2026-12-18T09:00:00Z",source="timestamped contest export",entries=[
                   dict(entry_id="mine",player_ids=chosen_ids,captain_id=chosen_ids[0],vice_captain_id=chosen_ids[1],mine=True,observed_at="2026-12-18T09:00:00Z"),
                   dict(entry_id="other",player_ids=ids[5:11]+ids[16:21],captain_id="20",vice_captain_id="19",mine=False,observed_at="2026-12-18T09:00:00Z")])))}
    response=module.handler(event,None)
    assert response["statusCode"]==200,response
    body=json.loads(response["body"])
    assert body["rank_probability"]==0 and body["rank_estimate"]["tied_first_probability"]==0
    assert not body["rank_estimate"]["guaranteed_rank_one"]
    assert body["rank_estimate"]["scenarios"]==8
    assert body["rank_estimate"]["scenario_partition"]=="AUDIT_ONLY"
    assert body["rank_estimate"]["platform_lineups_validated"]
    assert body["contest_field_status"]=="CONDITIONAL_EMPIRICAL_NOT_HISTORICALLY_CALIBRATED"
    assert len(saved)==1
    persisted,output=saved[0]
    assert "contest_field" not in persisted
    assert persisted["contest_field_evidence"]["opponent_entry_count"]==1
    assert "entries" not in str(persisted)
    request=json.loads(event["body"])
    request["contest_field"]["entries"][0]["captain_id"]=chosen_ids[1]
    event["body"]=json.dumps(request)
    assert module.handler(event,None)["statusCode"]==400
    request["contest_field"]["entries"][0]["captain_id"]=chosen_ids[0]
    request["contest_field"]["observed_at"]="2026-12-18T10:00:01Z"
    event["body"]=json.dumps(request)
    assert module.handler(event,None)["statusCode"]==400
    assert len(saved)==1
    request["contest_field"]["observed_at"]="2026-12-18T09:00:00Z"
    request["contest_field"]["entries"][1]["player_ids"]=ids[11:]
    request["contest_field"]["entries"][1]["captain_id"]="20"
    request["contest_field"]["entries"][1]["vice_captain_id"]="19"
    event["body"]=json.dumps(request)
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
