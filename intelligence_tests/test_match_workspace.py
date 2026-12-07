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
