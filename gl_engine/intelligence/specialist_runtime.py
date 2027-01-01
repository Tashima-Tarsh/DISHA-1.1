"""Bounded S3 request/result bridge for the existing trained-model worker."""
from datetime import datetime, timezone
import hashlib
import json
import math
import os
import re
import time
from botocore.exceptions import BotoCoreError, ClientError

BUCKET=os.environ.get("SPECIALIST_BUCKET", "disha11-cricket-data-prod")
PREFIX=os.environ.get("SPECIALIST_PREFIX", "gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/candidate-worker/")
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

def receipt_status(s3,scope):
    receipt=read_json(s3,PREFIX+scope+"/receipt.json",32768)
    if (not isinstance(receipt,dict) or receipt.get("status")!="real_post_cutoff_fixture_smoke"
            or receipt.get("scope")!=scope or not isinstance(receipt.get("manifest_sha256"),str)
            or not re.fullmatch(r"[0-9a-f]{64}",receipt["manifest_sha256"])):
        return None,"verified_specialist_bundle_unavailable"
    loss,baseline=receipt.get("historical_loss"),receipt.get("frequency_baseline")
    if (not isinstance(loss,(int,float)) or not isinstance(baseline,(int,float))
            or not math.isfinite(loss) or not math.isfinite(baseline) or not 0<=loss<baseline):
        return None,"historical_baseline_gate_failed"
    return receipt,"verified_bundle"


def worker_online(s3,now=None):
    heartbeat=read_json(s3,LIVE_PREFIX+"heartbeat.json",4096)
    try:
        timestamp=datetime.fromisoformat(heartbeat["updated_at"])
        age=((now or datetime.now(timezone.utc))-timestamp).total_seconds()
        return 0<=age<=45
    except (TypeError,ValueError,KeyError):
        return False


def health(s3,*,now=None):
    # Read-only status: a healthy worker does not certify fixture/contest predictions.
    cohorts={}
    for scope in ("t20-male","t20-female","odi-male","odi-female"):
        try:
            receipt,status=receipt_status(s3,scope)
            cohorts[scope]={"status":status}
            if receipt:
                cohorts[scope].update({k:receipt[k] for k in ("manifest_sha256","historical_loss","frequency_baseline")})
        except (ValueError,BotoCoreError,ClientError,TypeError,KeyError):
            cohorts[scope]={"status":"receipt_check_failed"}
    try:
        online=worker_online(s3,now)
    except (ValueError,BotoCoreError,ClientError,TypeError,KeyError):
        online=False
    return {"worker_online":online,"cohorts":cohorts,"qualified_production_model":False}


def acquire(s3,fixture,team_a,team_b,*,wait_seconds=5,specialist="fusion",competition=None):
    fmt="t20" if fixture.format in ("T20","IT20") else fixture.format.lower()
    if fmt not in ("t20","odi"):return None,None,"unsupported_format"
    scope=f"{fmt}-{fixture.gender}"
    receipt,status=receipt_status(s3,scope)
    if receipt is None:return None,None,status
    digest=receipt["manifest_sha256"]
    if not worker_online(s3):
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
