"""Private immutable research snapshots; authorization comes from API Gateway."""
import datetime
import hashlib
import json
import re
import uuid

OWNER = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
RECORD = re.compile(r"^[0-9a-f]{32}$")

PUBLIC_OWNER = "00000000-0000-0000-0000-000000000000"


def key(owner, record_id):
    if not isinstance(owner,str) or not OWNER.fullmatch(owner):
        raise ValueError("Authenticated owner required")
    if not isinstance(record_id,str) or not RECORD.fullmatch(record_id):
        raise ValueError("Invalid record ID")
    return f"private-research/v1/{owner}/{record_id}.json"


def _iam_owner(context):
    """Map a verified same-account API Gateway IAM principal to a stable owner.

    An IAM role's immutable principal ID defines an admin workspace shared by
    its authorized sessions. No client-supplied owner, role name or token is
    trusted. Legacy Cognito records keep their existing namespaces.
    """
    identity = context.get("identity") or {}
    account = context.get("accountId")
    if (not isinstance(account, str) or not re.fullmatch(r"[0-9]{12}", account)
            or identity.get("accountId") != account):
        return None
    arn = identity.get("userArn")
    caller = identity.get("caller")
    if not isinstance(arn, str) or not isinstance(caller, str):
        return None
    principal = caller.split(":", 1)[0]
    if re.fullmatch(r"arn:aws:iam::" + account + r":user/.+", arn):
        valid = re.fullmatch(r"AIDA[A-Z0-9]{12,64}", principal) is not None and ":" not in caller
    elif re.fullmatch(r"arn:aws:sts::" + account + r":assumed-role/[^/]+/.+", arn):
        valid = re.fullmatch(r"AROA[A-Z0-9]{12,64}", principal) is not None and ":" in caller
    else:
        valid = False
    if not valid:
        return None
    return str(uuid.uuid5(uuid.NAMESPACE_URL, f"disha11-iam-v1:{account}:{principal}"))


def owner_from_event(event):
    context = event.get("requestContext") or {}
    iam = _iam_owner(context)
    if iam is not None:
        return iam
    # Backward compatible during migration; no live Cognito route is required.
    claims = (context.get("authorizer") or {}).get("claims") or {}
    sub = claims.get("sub")
    if sub == PUBLIC_OWNER:
        return PUBLIC_OWNER
    if isinstance(sub,str) and OWNER.fullmatch(sub):
        return sub
    return None

def canonical(obj):
    return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def save(s3,bucket,owner,kind,match_id,request,report,*,forecast_id=None):
    if kind not in ("analysis","result","team","forecast","evaluation","fixture"): raise ValueError("Invalid record kind")
    replayable = kind in ("team", "fixture") or (kind == "analysis" and "simulation" in report)
    identity = [owner, kind, match_id, forecast_id, request, report]
    record_id = hashlib.sha256(canonical(identity)).hexdigest()[:32] if replayable else uuid.uuid4().hex
    record={"record_id":record_id,"kind":kind,"match_id":match_id,"public":owner==PUBLIC_OWNER,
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

