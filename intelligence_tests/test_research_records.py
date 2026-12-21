from datetime import datetime,timezone
from io import BytesIO
import pytest
from gl_engine.intelligence.research_records import owner_from_event,key,save,load,list_records,PUBLIC_OWNER

A="12345678-1234-1234-1234-123456789abc"
B="abcdef12-1234-1234-1234-123456789abc"

class Store:
    def __init__(self):self.data={}
    def put_object(self,**p):
        assert p["IfNoneMatch"]=="*" and p["ServerSideEncryption"]=="AES256"
        assert p["Key"] not in self.data
        self.data[p["Key"]]=p["Body"]
    def get_object(self,**p):
        raw=self.data[p["Key"]]
        return {"Body":BytesIO(raw),"ContentLength":len(raw)}
    def list_objects_v2(self,**p):
        return {"Contents":[{"Key":k,"LastModified":datetime.now(timezone.utc)} for k in self.data if k.startswith(p["Prefix"])]}

def test_owner_only_from_authorizer():
    assert owner_from_event({"body":A,"sub":A}) is None
    assert owner_from_event({"requestContext":{"authorizer":{"claims":{"sub":A}}}})==A
    with pytest.raises(ValueError):key(A,"../other")
    with pytest.raises(ValueError):key("../", "0"*32)

def test_records_are_private_immutable_and_result_minimized():
    s=Store()
    a=save(s,"bucket",A,"analysis","match",{"fixture":{"match_id":"match"}},{"research_only":True})
    r=load(s,"bucket",A,a["record_id"])
    assert r["request"]["fixture"]["match_id"]=="match"
    assert len(r["request_sha256"])==64
    with pytest.raises(KeyError):load(s,"bucket",B,a["record_id"])
    assert list_records(s,"bucket",B)["records"]==[]
    b=save(s,"bucket",A,"result","match",{"entries":[{"entry_id":"private-other-entry"}]},{"rank":2},forecast_id=a["record_id"])
    result=load(s,"bucket",A,b["record_id"])
    assert "request" not in result
    assert result["forecast_id"]==a["record_id"]
    assert len(list_records(s,"bucket",A)["records"])==2

def test_handler_owner_gate_and_inventory(monkeypatch):
    import importlib.util
    from pathlib import Path
    import json
    boto3=pytest.importorskip("boto3")
    monkeypatch.setattr(boto3,"client",lambda *a,**kw: Store())
    for k,v in {"DATA_BUCKET":"test","ARCHIVE_SHA":"test","MALE_MODEL_PREFIX":"male","FEMALE_MODEL_PREFIX":"female"}.items():
        monkeypatch.setenv(k,v)
    spec=importlib.util.spec_from_file_location("research_handler_test",Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    mod=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    calls=[]
    def resolve(gender,match_format):
        calls.append((gender,match_format))
        return None
    monkeypatch.setattr(mod,"manifest",resolve)
    def invoke(route,owner=None):
        event={"httpMethod":"GET","pathParameters":{"proxy":route}}
        if owner:event["requestContext"]={"authorizer":{"claims":{"sub":owner}}}
        return mod.handler(event,None)
    assert invoke("models")["statusCode"]==200
    assert set(calls)=={("male","T20"),("female","T20"),("male","ODI"),("female","ODI")}
    assert len(calls)==4
    assert invoke("records")["statusCode"]==200
    assert invoke("models")["statusCode"]==200
    assert invoke("workspace")["statusCode"]==403
    r=invoke("records",A)
    assert r["statusCode"]==200 and json.loads(r["body"])["records"]==[]


def test_public_records_use_authorized_storage_prefix_and_public_metadata():
    s=Store()
    public=save(s,"bucket",PUBLIC_OWNER,"analysis","match",{"fixture":{"match_id":"match"}},{"simulation":{},"research_only":True})
    private=save(s,"bucket",A,"analysis","match",{"fixture":{"match_id":"match"}},{"simulation":{},"research_only":True})
    assert key(PUBLIC_OWNER,public["record_id"]).startswith("private-research/v1/00000000-")
    assert key(A,private["record_id"]).startswith("private-research/v1/12345678-")
    assert load(s,"bucket",PUBLIC_OWNER,public["record_id"])["public"] is True
    assert load(s,"bucket",A,private["record_id"])["public"] is False
    assert public["record_id"]!=private["record_id"]
    assert load(s,"bucket",PUBLIC_OWNER,public["record_id"])["record_id"]==public["record_id"]
    assert load(s,"bucket",A,private["record_id"])["record_id"]==private["record_id"]
    assert owner_from_event({"requestContext":{"authorizer":{"claims":{"sub":PUBLIC_OWNER}}}})==PUBLIC_OWNER



def test_iam_admin_owner_is_same_account_stable_and_not_a_cognito_id():
    account = "123456789012"
    role_id = "AROAABCDEFGHIJKLMNOPQ"
    def event(session, account_id=account, principal=role_id):
        return {"requestContext": {"accountId": account, "identity": {
            "accountId": account_id, "caller": principal + ":" + session,
            "userArn": "arn:aws:sts::" + account_id + ":assumed-role/Admin/" + session,
        }}}
    owner = owner_from_event(event("session-one"))
    assert owner is not None and owner != PUBLIC_OWNER and owner != A
    assert owner == owner_from_event(event("session-two"))
    assert owner != owner_from_event(event("session-one", principal="AROAQRSTUVWXYZABCDE"))
    assert owner_from_event(event("session-one", account_id="999999999999")) is None
    assert owner_from_event({"body": event("session-one")}) is None
    assert owner_from_event({"requestContext": {"identity": event("session-one")["requestContext"]["identity"]}}) is None
