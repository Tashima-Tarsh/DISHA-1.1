"""Owner-bound, content-addressed transport for observed contest evidence."""
import base64
import hashlib
import json
import re
from urllib.parse import parse_qs, urlsplit
from .research_records import OWNER, PUBLIC_OWNER, canonical

MAX_BYTES = 256 * 1024 * 1024

def _key(owner, ref):
    if not isinstance(owner,str) or not OWNER.fullmatch(owner) or owner == PUBLIC_OWNER:
        raise ValueError("Authenticated private owner required for contest evidence")
    if not isinstance(ref,dict) or set(ref) != {"sha256","bytes"}:
        raise ValueError("Exact contest field reference required")
    digest, size = ref["sha256"], ref["bytes"]
    if not isinstance(digest,str) or not re.fullmatch(r"[0-9a-f]{64}",digest) or type(size) is not int or not 1 <= size <= MAX_BYTES:
        raise ValueError("Invalid bounded contest field reference")
    return f"private-research/v1/{owner}/contest-fields/{digest}.json"

def upload_ticket(s3,bucket,owner,ref):
    key = _key(owner,ref)
    checksum = base64.b64encode(bytes.fromhex(ref["sha256"])).decode()
    headers = {"Content-Type":"application/json","Content-Length":str(ref["bytes"]),
               "x-amz-checksum-sha256":checksum,"x-amz-server-side-encryption":"AES256",
               "If-None-Match":"*"}
    url = s3.generate_presigned_url("put_object",Params={"Bucket":bucket,"Key":key,
        "ContentType":"application/json","ContentLength":ref["bytes"],"ChecksumSHA256":checksum,
        "ServerSideEncryption":"AES256","IfNoneMatch":"*"},ExpiresIn=300,HttpMethod="PUT")
    query=parse_qs(urlsplit(url).query)
    signed=set(query.get("X-Amz-SignedHeaders",[""])[0].split(";"))
    required={k.lower() for k in headers}|{"host"}
    if (query.get("X-Amz-Algorithm")!=["AWS4-HMAC-SHA256"]
            or not query.get("X-Amz-Signature") or not required<=signed):
        raise RuntimeError("S3 signed upload does not bind all required headers")
    return {"reference":ref,"upload_url":url,"headers":headers,"expires_in_seconds":300}

def read_field(s3,bucket,owner,ref):
    key = _key(owner,ref)
    response = s3.get_object(Bucket=bucket,Key=key)
    body=response["Body"]
    try:
        if response.get("ContentLength") != ref["bytes"]:
            raise ValueError("Contest field size mismatch")
        raw=body.read(ref["bytes"]+1)
    finally:
        body.close()
    if len(raw)!=ref["bytes"] or hashlib.sha256(raw).hexdigest()!=ref["sha256"]:
        raise ValueError("Contest field checksum mismatch")
    field=json.loads(raw)
    if not isinstance(field,dict):
        raise ValueError("Contest field must be a JSON object")
    return field

def store_evidence(s3,bucket,owner,evidence):
    """Retain inline result evidence immutably, just like referenced evidence."""
    raw=canonical(evidence)
    ref={"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw)}
    key=_key(owner,ref)
    try:
        s3.put_object(Bucket=bucket,Key=key,Body=raw,ContentType="application/json",
                      ServerSideEncryption="AES256",IfNoneMatch="*")
    except Exception as exc:
        if getattr(exc,"response",{}).get("Error",{}).get("Code") not in ("412","PreconditionFailed"):
            raise
        read_field(s3,bucket,owner,ref)
    return ref
