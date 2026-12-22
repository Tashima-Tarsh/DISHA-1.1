"""Bounded S3 request/result bridge for the existing trained-model worker."""
from datetime import datetime, timezone
import hashlib
import json
import time
from botocore.exceptions import ClientError

BUCKET="disha11-cricket-data-prod"
PREFIX="experiments/20261222/multimodel-v2/"
LIVE_PREFIX=PREFIX+"live/"
MAX_RESPONSE=2_000_000

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def read_json(s3,key,limit=MAX_RESPONSE):
    try:
        obj=s3.get_object(Bucket=BUCKET,Key=key)
    except ClientError as exc:
        if exc.response.get("Error",{}).get("Code") in ("NoSuchKey","404","AccessDenied","403"):return None
        raise
    if obj.get("ContentLength",0)>limit: raise ValueError("Specialist runtime object exceeds limit")
    data=obj["Body"].read(limit+1)
    if len(data)>limit: raise ValueError("Specialist runtime object exceeds limit")
    return json.loads(data)

def acquire(s3,fixture,team_a,team_b,*,wait_seconds=5,specialist="fusion",competition=None):
    fmt="t20" if fixture.format in ("T20","IT20") else fixture.format.lower()
    if fmt not in ("t20","odi"):return None,None,"unsupported_format"
    scope=f"{fmt}-{fixture.gender}"
    receipt=read_json(s3,PREFIX+scope+"/receipt.json",32768)
    if not receipt or receipt.get("status")!="real_post_cutoff_fixture_smoke" or receipt.get("scope")!=scope:
        return None,None,"verified_specialist_bundle_unavailable"
    digest=receipt["manifest_sha256"]
    if not receipt.get("historical_loss",float("inf"))<receipt.get("frequency_baseline",0):
        return None,None,"historical_baseline_gate_failed"
    heartbeat=read_json(s3,LIVE_PREFIX+"heartbeat.json",4096)
    if not heartbeat or (datetime.now(timezone.utc)-datetime.fromisoformat(heartbeat["updated_at"])).total_seconds()>45:
        return None,None,"worker_unavailable"
    req={"manifest_sha256":digest,"fixture":{"match_id":fixture.match_id,"date":fixture.match_date.isoformat(),
         "format":fmt,"gender":fixture.gender,"teams":[list(team_a),list(team_b)]}}
    if specialist!="fusion":req["specialist"]=specialist
    if fixture.venue and fixture.gender=="male" and fmt=="t20" and competition in ("IPL","BBL","Indian Premier League","Big Bash League"):
        req["weather"]={"competition":competition,"venue":fixture.venue}
    data=canonical(req)
    identifier=hashlib.sha256(data).hexdigest()
    key=LIVE_PREFIX+"results/"+identifier+".json"
    deadline=time.monotonic()+wait_seconds
    result=read_json(s3,key)
    if result is None:
        s3.put_object(Bucket=BUCKET,Key=LIVE_PREFIX+"requests/"+identifier+".json",Body=data,ContentType="application/json")
        while time.monotonic()<deadline:
            time.sleep(.5)
            result=read_json(s3,key)
            if result is not None:break
    if result is None:return None,None,"worker_pending"
    if result.get("request_sha256")!=identifier:raise ValueError("Specialist response identity mismatch")
    if result.get("status")!="completed":return None,None,"worker_rejected_fixture"
    return result["prediction"],digest,"applied"
