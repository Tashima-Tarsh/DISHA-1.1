"""Private immutable research snapshots; authorization comes from API Gateway."""
import datetime
import hashlib
import json
import re
import uuid

OWNER = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
RECORD = re.compile(r"^[0-9a-f]{32}$")

def owner_from_event(event):
    claims = ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}
    sub = claims.get("sub")
    if not isinstance(sub,str) or not OWNER.fullmatch(sub):
        return None
    return sub

PUBLIC_OWNER = "00000000-0000-0000-0000-000000000000"


def key(owner, record_id):
    if not isinstance(owner,str) or not OWNER.fullmatch(owner):
        raise ValueError("Authenticated owner required")
    if not isinstance(record_id,str) or not RECORD.fullmatch(record_id):
        raise ValueError("Invalid record ID")
    namespace = "public-research/v1" if owner == PUBLIC_OWNER else "private-research/v1"
    return f"{namespace}/{owner}/{record_id}.json"


def owner_from_event(event):
    claims = ((event.get("requestContext") or {}).get("authorizer") or {}).get("claims") or {}
    sub = claims.get("sub")
    if sub == PUBLIC_OWNER:
        return PUBLIC_OWNER
    if isinstance(sub,str) and OWNER.fullmatch(sub):
        return sub
    return None

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def save(s3,bucket,owner,kind,match_id,request,report,*,forecast_id=None):
    if kind not in ("analysis","result","team"): raise ValueError("Invalid record kind")
    replayable = kind == "team" or (kind == "analysis" and "simulation" in report)
    identity = [owner, kind, match_id, forecast_id, request, report]
    record_id = hashlib.sha256(canonical(identity)).hexdigest()[:32] if replayable else uuid.uuid4().hex
    record={"record_id":record_id,"kind":kind,"match_id":match_id,
            "recorded_at":datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "request_sha256":hashlib.sha256(canonical(request)).hexdigest(),
            "forecast_id":forecast_id,"report":report}
    # Save analysis inputs for reproducibility; omit other contest participants' records.
    if kind in ("analysis","team"):record["request"]=request
    raw=canonical(record)
    if len(raw)>2_000_000:raise ValueError("Research record too large")
    try:
        s3.put_object(Bucket=bucket,Key=key(owner,record_id),Body=raw,ContentType="application/json",
                      ServerSideEncryption="AES256",IfNoneMatch="*")
    except Exception as exc:
        if not replayable or getattr(exc, "response", {}).get("Error", {}).get("Code") not in ("412", "PreconditionFailed"):
            raise
        previous = load(s3, bucket, owner, record_id)
        if canonical(previous) != canonical({**record, "recorded_at": previous["recorded_at"]}):
            raise RuntimeError("Conflicting immutable research record") from exc
        record = previous
    return {"record_id":record_id,"recorded_at":record["recorded_at"],"kind":kind}

def load(s3,bucket,owner,record_id):
    response=s3.get_object(Bucket=bucket,Key=key(owner,record_id))
    if response.get("ContentLength",0)>2_000_000:raise RuntimeError("Research record too large")
    record=json.loads(response["Body"].read(2_000_001))
    if record.get("record_id")!=record_id:raise RuntimeError("Record identity mismatch")
    return record

def list_records(s3,bucket,owner,token=None):
    prefix=key(owner,"0"*32).rsplit("/",1)[0]+"/"
    params={"Bucket":bucket,"Prefix":prefix,"MaxKeys":100}
    if token is not None:
        if not isinstance(token,str) or not 1<=len(token)<=2048:raise ValueError("Invalid page token")
        params["ContinuationToken"]=token
    r=s3.list_objects_v2(**params)
    return {"records":[{"record_id":x["Key"][len(prefix):-5],"last_modified":x["LastModified"].isoformat()}
                       for x in r.get("Contents",[]) if x["Key"].startswith(prefix) and x["Key"].endswith(".json") and RECORD.fullmatch(x["Key"][len(prefix):-5])],
            "next_token":r.get("NextContinuationToken")}
