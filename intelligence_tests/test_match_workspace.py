from io import BytesIO
import json
import pytest
from botocore.exceptions import ClientError
from gl_engine.intelligence.match_workspace import workspace_key, save_workspace, get_workspace, FIELDS
from gl_engine.intelligence.research_records import save

A="12345678-1234-1234-1234-123456789abc"
B="abcdef12-1234-1234-1234-123456789abc"
class Store:
    def __init__(self): self.data={};self.n=0
    def get_object(self,**kw):
        if kw["Key"] not in self.data: raise ClientError({"Error":{"Code":"NoSuchKey"}},"GetObject")
        body,tag=self.data[kw["Key"]]
        return {"Body":BytesIO(body),"ContentLength":len(body),"ETag":tag}
    def put_object(self,**kw):
        k=kw["Key"]
        if (kw.get("IfNoneMatch")=="*" and k in self.data) or ("IfMatch" in kw and (k not in self.data or self.data[k][1]!=kw["IfMatch"])):
            raise ClientError({"Error":{"Code":"PreconditionFailed"}},"PutObject")
        self.n+=1;tag='"'+format(self.n,"032x")+'"'
        self.data[k]=(kw["Body"],tag);return {"ETag":tag}
def draft(mid):
    return {**{k:"" for k in FIELDS},"id":mid,"xi":[],"attested":False,"roleBounds":[""]*8}
def test_private_slots_and_optimistic_write():
    s=Store()
    assert get_workspace(s,"bucket",A,"1")["draft"] is None
    a=save_workspace(s,"bucket",A,"1",draft("match-a"),None)
    b=save_workspace(s,"bucket",A,"2",draft("match-b"),None)
    assert get_workspace(s,"bucket",B,"1")["draft"] is None
    assert get_workspace(s,"bucket",A,"1")["draft"]["id"]=="match-a"
    assert get_workspace(s,"bucket",A,"2")["draft"]["id"]=="match-b"
    save_workspace(s,"bucket",A,"1",draft("new"),a["etag"])
    with pytest.raises(ClientError):save_workspace(s,"bucket",A,"1",draft("stale"),a["etag"])
    with pytest.raises(ValueError):workspace_key(A,"../2")
def test_foreign_analysis_reference_rejected():
    s=Store();r=save(s,"bucket",A,"analysis","match-a",{}, {})
    with pytest.raises(ClientError):save_workspace(s,"bucket",B,"1",draft("match-a"),None,r["record_id"])
    with pytest.raises(ValueError):save_workspace(s,"bucket",A,"1",draft("match-b"),None,r["record_id"])


@pytest.fixture
def runtime(monkeypatch):
    # Import the actual packaged Lambda entrypoint, not a substitute API.
    import boto3
    import importlib.util
    from pathlib import Path
    s = Store()
    monkeypatch.setattr(boto3, "client", lambda service: s)
    for key, val in {"DATA_BUCKET":"bucket", "ARCHIVE_SHA":"unit",
                     "MALE_MODEL_PREFIX":"models/male", "FEMALE_MODEL_PREFIX":"models/female"}.items():
        monkeypatch.setenv(key, val)
    spec = importlib.util.spec_from_file_location(
        "tested_runtime", Path(__file__).resolve().parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module, s


def invoke(runtime, path, method="GET", owner=A, query=None, body=None):
    module, _ = runtime
    event = {"pathParameters":{"proxy":path}, "httpMethod":method,
             "queryStringParameters":query or {},
             "requestContext":{"authorizer":{"claims":{"sub":owner}}} if owner else {}}
    if body is not None:
        event["body"] = json.dumps(body)
    result = module.handler(event, None)
    return result["statusCode"], json.loads(result["body"])


def test_packaged_workspace_routes_and_owner_boundary(runtime):
    assert invoke(runtime, "workspace", owner=None, query={"slot":"1"})[0] == 403
    assert invoke(runtime, "workspace", "POST", owner=None, body={})[0] == 403
    status, initial = invoke(runtime, "workspace", query={"slot":"1"})
    assert status == 200 and initial["draft"] is None
    payload = {"slot":"1","draft":draft("match-a"),"etag":None,"analysis_id":None}
    status, saved = invoke(runtime, "workspace", "POST", body=payload)
    assert status == 200 and saved["draft"]["id"] == "match-a"
    assert invoke(runtime, "workspace", "POST", body=payload)[0] == 409
    assert invoke(runtime, "workspace", owner=B, query={"slot":"1"})[1]["draft"] is None
    assert invoke(runtime, "workspace", query={"slot":"1"})[1]["etag"] == saved["etag"]


def test_packaged_lineup_route_persists_real_solver_result(runtime):
    _, s = runtime
    ids = [f"p{i}" for i in range(22)]
    pool = [{"id":p,"role":("WK","BAT","AR","BOWL")[i%4],"credits":8,
             "ownership":25,"side":"A" if i<11 else "B","source":"unit-test evidence"}
            for i,p in enumerate(ids)]
    players = [{"id":p["id"],"side":p["side"],"name":p["id"],"mean":30+i,
                "quantiles":[20+i,30+i,40+i]} for i,p in enumerate(pool)]
    record = save(s,"bucket",A,"analysis","match-a",{},{"research_only":True,"players":players})
    request = {"analysis_id":record["record_id"],"pool":pool,
               "rules":{"credit_budget":100,"max_per_side":7,"captain_multiplier":2,
                        "vice_multiplier":1.5,"role_limits":{r:[1,8] for r in ("WK","BAT","AR","BOWL")},
                        "source":"unit-test rules"},
               "mode":"SL","ownership_weight":0}
    assert invoke(runtime,"lineup","POST",owner=None,body=request)[0] == 403
    assert invoke(runtime,"lineup","POST",owner=B,body=request)[0] == 404
    status, team = invoke(runtime,"lineup","POST",body=request)
    assert status == 200 and len(team["players"]) == 11
    assert sum(p["captain"] for p in team["players"]) == 1
    assert sum(p["vice_captain"] for p in team["players"]) == 1
    status, saved = invoke(runtime,"record",query={"id":team["storage"]["record_id"]})
    assert status == 200 and saved["kind"] == "team" and saved["forecast_id"] == record["record_id"]


def test_independent_match_workspaces():
    s=Store()
    ids=["a"*32,"b"*32,"c"*32]
    for i,slot in enumerate(ids):
        save_workspace(s,"bucket",A,slot,draft(f"match-{i}"),None)
    for i,slot in enumerate(ids):
        assert get_workspace(s,"bucket",A,slot)["draft"]["id"]==f"match-{i}"
        assert get_workspace(s,"bucket",B,slot)["draft"] is None
    with pytest.raises(ClientError):
        save_workspace(s,"bucket",A,ids[0],draft("overwrite"),None)
    assert get_workspace(s,"bucket",A,ids[0])["draft"]["id"]=="match-0"
