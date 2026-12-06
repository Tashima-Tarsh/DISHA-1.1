from datetime import datetime,timezone
from io import BytesIO
import pytest
from gl_engine.intelligence.research_records import owner_from_event,key,save,load,list_records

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
