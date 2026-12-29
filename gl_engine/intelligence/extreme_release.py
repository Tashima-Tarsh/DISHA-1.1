"""One versioned S3 object per release. Never consult future player history."""
from datetime import date, datetime, timezone
from functools import lru_cache
import hashlib
import json
import logging
import os
import re
import time

KEY = "runtime/v1/bbl-extremes/active.json"


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(model):
    return hashlib.sha256(encode(model)).hexdigest()


def skill(model):
    v = model["validation"]
    if not (model["event"] == "50+ runs or 3+ bowling wickets"
            and re.fullmatch("[0-9a-f]{64}", model["sha256"])
            and date.fromisoformat(v["start"]) < date.fromisoformat(model["through"])
            and type(model["matches"]) is int and model["matches"] >= 600
            and type(v["players"]) is int and v["players"] >= 2000
            and type(v["events"]) is int and 0 < v["events"] < v["players"]
            and 0 < v["brier"] < v["baseline_brier"] <= 1
            and v["events"]/v["players"] < v["highest_decile_event_rate"] <= 1
            and len(model["players"]) >= 500):
        raise ValueError("Invalid BBL model or failed chronological validation")
    for pid, (n, p) in model["players"].items():
        if not (re.fullmatch("[0-9a-f]{8}", pid) and type(n) is int and 1 <= n <= 12
                and type(p) in (int, float) and 0 <= p <= 1):
            raise ValueError("Invalid BBL player history")
    return 1 - v["brier"]/v["baseline_brier"]


def unpack(raw):
    doc = json.loads(raw)
    if doc["schema"] != 1 or doc["sha256"] != digest(doc["model"]):
        raise ValueError("Invalid BBL release digest")
    skill(doc["model"])
    return doc["model"]


def improves(new, old):
    return (new["through"] > old["through"] and new["matches"] > old["matches"]
            and new["players"].keys() >= old["players"].keys()
            and skill(new) >= skill(old))


def promote(s3, bucket, candidate, bundled, revision, bootstrap=False):
    args = dict(Bucket=bucket, Key=KEY)
    current = bundled
    condition = {"IfNoneMatch": "*"}
    try:
        response = s3.get_object(**args)
    except s3.exceptions.NoSuchKey:
        pass
    else:
        current = unpack(response["Body"].read())
        if bootstrap:
            return "Already initialized"
        condition = {"IfMatch": response["ETag"]}
    skill(candidate)
    if bootstrap:
        if candidate != bundled:
            raise ValueError("Bootstrap requires packaged model")
    elif not (improves(candidate, current) and improves(candidate, bundled)):
        return "Retained incumbent (no newer qualifying model)"
    now = datetime.now(timezone.utc)
    if date.fromisoformat(candidate["through"]) > now.date():
        raise ValueError("Future training data")
    body = encode(dict(schema=1, model=candidate, sha256=digest(candidate),
                       previous_digest=digest(current), revision=revision, promoted_at=now.isoformat()))
    written = s3.put_object(**args, **condition, Body=body, ContentType="application/json",
                            ServerSideEncryption="AES256")
    if unpack(s3.get_object(**args)["Body"].read()) != candidate:
        raise ValueError("Release readback mismatch")
    return f"Published {candidate['through']} {digest(candidate)} version {written.get('VersionId')}"


@lru_cache(maxsize=1)
def active(bucket, minute):
    import boto3
    from botocore.config import Config
    s3 = boto3.client("s3", config=Config(connect_timeout=2, read_timeout=2, retries={"max_attempts": 1}))
    return unpack(s3.get_object(Bucket=bucket, Key=KEY)["Body"].read())


def select(bundled, day):
    if os.getenv("AWS_LAMBDA_FUNCTION_NAME") and os.getenv("DATA_BUCKET"):
        try:
            live = active(os.environ["DATA_BUCKET"], int(time.time() // 60))
            if live["through"] < day and (live == bundled or improves(live, bundled)):
                return live, "S3"
        except Exception as exc:
            logging.warning("BBL release unavailable (%s), using package", type(exc).__name__)
    return bundled, "packaged"
