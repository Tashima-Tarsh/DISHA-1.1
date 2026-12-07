"""Private match snapshots using the existing S3 owner boundary.

Match drafts are caller evidence, never predictions. Analysis/team records remain
immutable and are separately loaded by the authenticated owner.
"""
import datetime
import json
import re
from botocore.exceptions import ClientError
from .research_records import OWNER, RECORD, canonical, load

MATCH = re.compile(r"^[A-Za-z0-9_-]{1,100}$")
FIELDS = {"id","date","competition","gender","format","teamA","teamB","venue","pitch","source","pool","xi","batFirst","attested","budget","maxSide","captain","vice","rulesSource","roleBounds","ownershipWeight"}

EXTRA_FIELDS = {"evidenceText","weather","pitchType","paceWickets","spinWickets","venueMatches","firstAverage","secondAverage","venueAverage","teamAForm","teamBForm"}

def workspace_key(owner, slot):
    if not isinstance(owner,str) or not OWNER.fullmatch(owner): raise ValueError("Authenticated owner required")
    if slot not in ("1","2"): raise ValueError("Workspace slot must be 1 or 2")
    return f"private-research/v1/{owner}/workspaces/{slot}.json"

def validate_draft(d):
    if not isinstance(d,dict) or not FIELDS<=set(d)<=FIELDS|EXTRA_FIELDS: raise ValueError("Exact match draft fields required")
    for k in set(d)-{"xi","attested","roleBounds"}:
        if not isinstance(d[k],str) or len(d[k])>(30000 if k in ("pool","evidenceText") else 1000): raise ValueError("Invalid draft field: "+k)
    if d["id"] and not MATCH.fullmatch(d["id"]): raise ValueError("Invalid match ID")
    if d["date"]: datetime.date.fromisoformat(d["date"])
    if d["gender"] not in ("","male","female") or d["format"] not in ("","T20","IT20","ODI","T10") or d["batFirst"] not in ("","A","B"): raise ValueError("Invalid match context")
    if type(d["attested"]) is not bool: raise ValueError("Invalid confirmation")
    if not isinstance(d["xi"],list) or len(d["xi"])>22 or any(not isinstance(v,str) or not MATCH.fullmatch(v) for v in d["xi"]) or len(set(d["xi"]))!=len(d["xi"]): raise ValueError("Invalid confirmed player IDs")
    if not isinstance(d["roleBounds"],list) or len(d["roleBounds"])!=8 or any(not isinstance(v,str) or len(v)>10 for v in d["roleBounds"]): raise ValueError("Invalid role bounds")
    return d

def get_workspace(s3,bucket,owner,slot):
    k=workspace_key(owner,slot)
    try: r=s3.get_object(Bucket=bucket,Key=k)
    except ClientError as exc:
        if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404"): return {"slot":slot,"draft":None,"etag":None}
        raise
    if r.get("ContentLength",0)>100000: raise RuntimeError("Workspace record too large")
    v=json.loads(r["Body"].read(100001))
    if v.get("slot")!=slot: raise RuntimeError("Workspace identity mismatch")
    validate_draft(v["draft"])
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
