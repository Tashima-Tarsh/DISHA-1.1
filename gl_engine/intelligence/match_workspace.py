"""Private match snapshots using the existing S3 owner boundary.

Match drafts are caller evidence, never predictions. Analysis/team records remain
immutable and are separately loaded by the authenticated owner.
"""
import datetime
import json
import re
from botocore.exceptions import ClientError
from .research_records import OWNER, RECORD, canonical, load

from .workspace_schema import MATCH, FIELDS, EXTRA_FIELDS, validate_draft

def workspace_key(owner, slot):
    if not isinstance(owner,str) or not OWNER.fullmatch(owner): raise ValueError("Authenticated owner required")
    if not isinstance(slot,str) or not re.fullmatch(r"(?:[12]|[0-9a-f]{32})",slot): raise ValueError("Invalid workspace identity")
    return f"private-research/v1/{owner}/workspaces/{slot}.json"

def get_workspace(s3,bucket,owner,slot):
    k=workspace_key(owner,slot)
    try: r=s3.get_object(Bucket=bucket,Key=k)
    except ClientError as exc:
        if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404"): return {"slot":slot,"draft":None,"etag":None}
        raise
    if r.get("ContentLength",0)>100000: raise RuntimeError("Workspace record too large")
    v=json.loads(r["Body"].read(100001))
    if v.get("slot")!=slot: raise RuntimeError("Workspace identity mismatch")
    if v.get("draft") is not None: validate_draft(v["draft"])
    return {**v,"etag":r["ETag"]}

def save_workspace(s3,bucket,owner,slot,draft,etag,analysis_id=None):
    k=workspace_key(owner,slot)
    validate_draft(draft)
    if etag is not None and (not isinstance(etag,str) or not re.fullmatch(r'"[a-f0-9]{32}(?:-\d+)?"',etag)): raise ValueError("Invalid workspace version")
    if analysis_id is not None:
        if not isinstance(analysis_id,str) or not RECORD.fullmatch(analysis_id): raise ValueError("Invalid analysis reference")
        record=load(s3,bucket,owner,analysis_id)
        fixture=record.get("request",{}).get("fixture",{})
        if (record.get("kind")!="analysis" or record.get("match_id")!=draft["id"] or not draft["attested"]
            or fixture.get("match_date")!=draft["date"] or fixture.get("gender")!=draft["gender"] or fixture.get("format")!=draft["format"]
            or fixture.get("source")!=draft["source"] or len(draft["xi"])!=22
            or set(draft["xi"])!={p.get("id") for p in record.get("report",{}).get("players",[])}):
            raise ValueError("Analysis does not match saved fixture evidence")
        expected={p.get("id"):p.get("side") for p in record["report"]["players"]}
        actual={}
        for line in draft["pool"].splitlines():
            if not line.strip(): continue
            parts=[x.strip() for x in line.split("|")]
            if len(parts) not in (6,10) or parts[0] in actual or parts[2] not in ("A","B"): raise ValueError("Invalid saved player pool")
            actual[parts[0]]="A" if parts[2]==draft["batFirst"] else "B"
        if not draft["batFirst"] or any(actual.get(pid)!=side for pid,side in expected.items()): raise ValueError("Analysis batting-side mismatch")
    v={"slot":slot,"draft":draft,"analysis_id":analysis_id,"updated_at":datetime.datetime.now(datetime.timezone.utc).isoformat()}
    raw=canonical(v)
    if len(raw)>100000: raise ValueError("Workspace too large")
    kw={"IfNoneMatch":"*"} if etag is None else {"IfMatch":etag}
    r=s3.put_object(Bucket=bucket,Key=k,Body=raw,ContentType="application/json",ServerSideEncryption="AES256",**kw)
    return {**v,"etag":r["ETag"]}


def list_workspaces(s3,bucket,owner,token=None):
    prefix=workspace_key(owner,"1").rsplit("/",1)[0]+"/"
    params={"Bucket":bucket,"Prefix":prefix,"MaxKeys":100}
    if token is not None:
        if not isinstance(token,str) or not 1<=len(token)<=2048: raise ValueError("Invalid page token")
        params["ContinuationToken"]=token
    response=s3.list_objects_v2(**params)
    entries=[]
    for item in response.get("Contents",[]):
        name=item["Key"][len(prefix):]
        if re.fullmatch(r"(?:[12]|[0-9a-f]{32})\.json",name):
            entries.append(name[:-5])
    return {"slots":entries,"next_token":response.get("NextContinuationToken")}
