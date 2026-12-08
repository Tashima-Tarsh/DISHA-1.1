"""Source-labelled fixture catalog. No inferred teams, format, toss or XI."""
import datetime as dt
import hashlib
import json
import os
import re
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from botocore.exceptions import ClientError

KEY="fixture-feed/v1/latest.json"
SOURCES={"espncricinfo":"https://www.cricinfo.com/","cricbuzz":"https://www.cricbuzz.com/"}

def normalize(provider, raw):
    if provider not in SOURCES or not isinstance(raw,dict):
        raise ValueError("Invalid source")
    identity=raw.get("id")
    if not isinstance(identity,(str,int)) or not str(identity).strip():
        raise ValueError("Missing source identity")
    teams=raw.get("teams")
    if not isinstance(teams,list) or len(teams)!=2 or any(not isinstance(t,str) or not t.strip() for t in teams) or teams[0].strip().casefold()==teams[1].strip().casefold():
        raise ValueError("Two actual source teams required")
    start=raw.get("start_utc")
    if start:
        parsed=dt.datetime.fromisoformat(start.replace("Z","+00:00"))
        if parsed.tzinfo is None: raise ValueError("Source timestamp requires timezone")
        start=parsed.astimezone(dt.timezone.utc).isoformat()
    status=raw.get("status")
    if status not in ("UPCOMING","LIVE","COMPLETED","CANCELLED"): status="UNKNOWN"
    fmt=raw.get("format")
    if fmt=="T20I":fmt="IT20"
    if fmt not in ("T20","IT20","ODI","T10","TEST"):fmt=None
    gender=raw.get("gender")
    if gender not in ("male","female"):gender=None
    toss=raw.get("toss")
    if not isinstance(toss,dict) or toss.get("winner") not in teams or toss.get("decision") not in ("bat","bowl"):toss=None
    xi=raw.get("playing_xi")
    if not isinstance(xi,dict) or set(xi)!=set(teams) or any(not isinstance(v,list) or len(v)!=11 or any(not isinstance(n,str) or not n.strip() for n in v) or len({n.strip().casefold() for n in v})!=11 for v in xi.values()):xi=None
    stable=hashlib.sha256((provider+":"+str(identity)).encode()).hexdigest()[:32]
    return {"id":stable,"provider":provider,"provider_id":str(identity),"source":SOURCES[provider],"teams":teams,"start_utc":start,"status":status,"format":fmt,"gender":gender,"competition":raw.get("competition"),"venue":raw.get("venue"),"scores":raw.get("scores"),"squads":raw.get("squads"),"toss":toss,"playing_xi":xi,"scorecard":raw.get("scorecard"),"verification":"SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED"}

def read(s3,bucket):
    try:
        body=s3.get_object(Bucket=bucket,Key=KEY)["Body"].read(4000001)
    except ClientError as e:
        if e.response.get("Error",{}).get("Code") in ("NoSuchKey","404"):
            return {"matches":[],"sources":{p:{"status":"NOT_CONFIGURED_OR_NOT_POLLED","url":u} for p,u in SOURCES.items()},"observed_at":None}
        raise
    if len(body)>4000000:raise ValueError("Feed snapshot too large")
    return json.loads(body)

def refresh(s3,bucket):
    previous=read(s3,bucket)
    matches={m["id"]:m for m in previous.get("matches",[])}
    health={}
    for provider,site in SOURCES.items():
        url=os.environ.get(provider.upper()+"_AUTHORIZED_FEED_URL")
        if not url:
            health[provider]={"status":"NOT_CONFIGURED","url":site}
            continue
        try:
            parsed=urlsplit(url)
            if parsed.scheme!="https" or not parsed.hostname or parsed.username or parsed.password:raise ValueError("HTTPS feed required")
            req=Request(url,headers={"Accept":"application/json","User-Agent":"DISHA-FixtureCatalog/1.0"})
            with urlopen(req,timeout=7) as response:
                body=response.read(2000001)
            if len(body)>2000000:raise ValueError("Provider response too large")
            data=json.loads(body)
            if not isinstance(data,dict) or not isinstance(data.get("matches"),list):raise ValueError("Invalid provider feed")
            items=[normalize(provider,x) for x in data["matches"]]
            for item in items:matches[item["id"]]=item
            health[provider]={"status":"OK","url":site,"count":len(items)}
        except Exception as exc:
            health[provider]={"status":"UNAVAILABLE","url":site,"error_type":type(exc).__name__}
    snapshot={"matches":sorted(matches.values(),key=lambda m:(m.get("start_utc") or "",m["id"]),reverse=True)[:500],"sources":health,"observed_at":dt.datetime.now(dt.timezone.utc).isoformat()}
    raw=json.dumps(snapshot,allow_nan=False).encode()
    if len(raw)>4000000:raise ValueError("Catalog exceeds storage limit")
    s3.put_object(Bucket=bucket,Key=KEY,Body=raw,ContentType="application/json",ServerSideEncryption="AES256")
    return snapshot
