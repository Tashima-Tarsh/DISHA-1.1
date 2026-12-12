"""Read-only, fail-closed GL run evidence access shared by CLI and MCP.

This validates provenance and artifact integrity, not contest-winning performance.
"""
import argparse
import hashlib
import json
import os
import re
from datetime import datetime, timezone

PROJECT = "DISHA-1.1"
REQUIRED_ARTIFACTS = ("joint_scores", "lineup_inputs", "evaluation")
MAX_MANIFEST = 256 * 1024
MAX_ARTIFACT = 128 * 1024 * 1024
TOKEN = re.compile(r"[A-Za-z0-9_-]{1,96}")
DIGEST = re.compile(r"[a-f0-9]{64}")

def token(value):
    if not isinstance(value, str) or not TOKEN.fullmatch(value):
        raise ValueError("Invalid match_id or run_id")
    return value

def require(ok, message):
    if not ok:
        raise ValueError(message)

def read_bytes(s3, bucket, owner, key, limit, version=None):
    args = {"Bucket": bucket, "ExpectedBucketOwner": owner, "Key": key}
    if version:
        args["VersionId"] = version
    response = s3.get_object(**args)
    stream = response["Body"]
    try:
        require(0 < response["ContentLength"] <= limit, "Object size outside approved bound")
        body = stream.read(limit + 1)
        require(len(body) == response["ContentLength"], "Object length mismatch")
        return body
    finally:
        stream.close()

def validate_manifest(doc, match_id, run_id):
    require(isinstance(doc, dict), "Manifest must be an object")
    require(doc.get("schema_version") == 1 and doc.get("project") == PROJECT, "Wrong schema or project")
    require(doc.get("match_id") == match_id and doc.get("run_id") == run_id, "Wrong fixture or run")
    require(doc.get("status") == "COMPLETED", "Run not completed")
    require(doc.get("confirmed_participants") is True, "Participants not confirmed")
    require(doc.get("designated_roles_verified") is True, "Designated roles not verified")
    require(type(doc.get("simulation_count")) is int and doc["simulation_count"] > 0, "Missing simulation count")
    require(type(doc.get("contest_capacity")) is int and doc["contest_capacity"] > 0, "Missing contest capacity")
    require(isinstance(doc.get("toss"), dict) and bool(doc["toss"].get("batting_first")), "Missing confirmed toss")
    for field in ("scoring_version", "model_version"):
        require(isinstance(doc.get(field), str) and bool(doc[field].strip()), f"Missing {field}")
    require(isinstance(doc.get("source_sha256"), str) and DIGEST.fullmatch(doc["source_sha256"]), "Missing dataset digest")
    players = doc.get("player_ids")
    require(isinstance(players, list) and len(players) in (22, 23, 24) and all(isinstance(x, str) and TOKEN.fullmatch(x) for x in players) and len(set(players)) == len(players), "Invalid player identities")
    for field in ("input_cutoff", "completed_at"):
        value = doc.get(field)
        require(isinstance(value, str), f"Missing {field}")
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        require(dt.tzinfo is not None, f"Timezone required for {field}")
    cutoff = datetime.fromisoformat(doc["input_cutoff"].replace("Z", "+00:00"))
    completed = datetime.fromisoformat(doc["completed_at"].replace("Z", "+00:00"))
    require(cutoff <= completed <= datetime.now(timezone.utc), "Invalid evidence timestamps")
    artifacts = doc.get("artifacts")
    require(isinstance(artifacts, dict), "Missing artifacts")
    for kind in REQUIRED_ARTIFACTS:
        item = artifacts.get(kind)
        require(isinstance(item, dict), f"Missing {kind}")
        require(isinstance(item.get("filename"), str) and re.fullmatch(r"[A-Za-z0-9_-]+\.[A-Za-z0-9.]+", item["filename"]) and ".." not in item["filename"], f"Invalid {kind} filename")
        require(isinstance(item.get("sha256"), str) and DIGEST.fullmatch(item["sha256"]), f"Invalid {kind} digest")
        require(type(item.get("size")) is int and 0 < item["size"] <= MAX_ARTIFACT, f"Invalid {kind} size")
        require(isinstance(item.get("version_id"), str) and item["version_id"] not in ("", "null"), f"Versioned {kind} required")
    require(len({artifacts[k]["filename"] for k in REQUIRED_ARTIFACTS}) == len(REQUIRED_ARTIFACTS), "Artifact paths must be distinct")
    return doc

def inspect_run(session, *, bucket, owner, expected_account, match_id, run_id):
    """Never searches unrelated buckets or switches accounts silently."""
    stage = "configuration"
    try:
        token(match_id)
        token(run_id)
        require(bool(bucket) and re.fullmatch(r"[0-9]{12}", owner or "") and re.fullmatch(r"[0-9]{12}", expected_account or ""), "Configure bucket, bucket owner and expected caller account")
        stage = "identity"
        identity = session.client("sts").get_caller_identity()
        require(identity["Account"] == expected_account, "AWS caller account mismatch")
        stage = "manifest"
        s3 = session.client("s3")
        root = f"gl_research/runs/{match_id}/{run_id}/"
        raw = read_bytes(s3, bucket, owner, root + "manifest.json", MAX_MANIFEST)
        doc = validate_manifest(json.loads(raw), match_id, run_id)
        checked = {}
        for kind in REQUIRED_ARTIFACTS:
            stage = kind
            item = doc["artifacts"][kind]
            data = read_bytes(s3, bucket, owner, root + item["filename"], MAX_ARTIFACT, item["version_id"])
            require(len(data) == item["size"] and hashlib.sha256(data).hexdigest() == item["sha256"], f"{kind} integrity mismatch")
            checked[kind] = {"size": len(data), "sha256": item["sha256"], "version_id": item["version_id"]}
        return {"project": PROJECT, "status": "EVIDENCE_READY_FOR_REVIEW", "match_id": match_id,
                "run_id": run_id, "simulation_count": doc["simulation_count"], "contest_capacity": doc["contest_capacity"],
                "model_version": doc["model_version"], "scoring_version": doc["scoring_version"],
                "source_sha256": doc["source_sha256"], "input_cutoff": doc["input_cutoff"],
                "completed_at": doc["completed_at"], "toss": doc["toss"], "player_ids": doc["player_ids"],
                "manifest_sha256": hashlib.sha256(raw).hexdigest(), "artifacts": checked,
                "predictive_certification": False}
    except Exception as exc:
        response = getattr(exc, "response", {})
        code = response.get("Error", {}).get("Code") if isinstance(response, dict) else None
        detail = str(exc) if isinstance(exc, ValueError) else (code or type(exc).__name__)
        return {"project": PROJECT, "status": "BLOCKED", "stage": stage, "reason": detail,
                "match_id": match_id, "run_id": run_id, "predictive_certification": False}

def research_session(profile=None):
    """Keep credential refresh inside botocore. Never copy temporary credentials."""
    import boto3
    from botocore.credentials import RefreshableCredentials

    region = os.environ.get("DISHA_AWS_REGION", "ap-southeast-2")
    session = boto3.Session(profile_name=profile, region_name=region)
    mode = os.environ.get("DISHA_CREDENTIAL_MODE", "default")
    if mode == "default":
        return session
    providers = {
        "instance": {"iam-role"},
        "renewable": {"iam-role", "assume-role", "assume-role-with-web-identity",
                      "sso", "login", "container-role"},
    }
    if mode not in providers:
        raise ValueError("Unknown credential mode")
    credentials = session.get_credentials()
    if not isinstance(credentials, RefreshableCredentials) or credentials.method not in providers[mode]:
        raise PermissionError("A renewable AWS provider is required")
    return session


def configured_inspection(match_id, run_id, profile=None):
    try:
        session = research_session(profile)
        return inspect_run(session, bucket=os.environ.get("DISHA_GL_BUCKET"),
                           owner=os.environ.get("DISHA_GL_BUCKET_OWNER"),
                           expected_account=os.environ.get("DISHA_EXPECTED_AWS_ACCOUNT"),
                           match_id=match_id, run_id=run_id)
    except Exception as exc:
        return {"project": PROJECT, "status": "BLOCKED", "stage": "session",
                "reason": type(exc).__name__, "predictive_certification": False}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("match_id")
    parser.add_argument("run_id")
    parser.add_argument("--profile")
    args = parser.parse_args()
    report = configured_inspection(args.match_id, args.run_id, args.profile)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "EVIDENCE_READY_FOR_REVIEW" else 2

if __name__ == "__main__":
    raise SystemExit(main())
