"""Publish immutable ST-vs-AS BBL identity and execution-gate evidence.

Reads the existing fixture feed and frozen incumbent; never executes a simulator
or saves a lineup. HERO11 evidence must be explicitly supplied and verified.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import boto3

from gl_engine.intelligence.bbl_st_as_evidence import identity_crosswalk, model_coverage, require_fixture_execution

PLAYERS = [("Sam Konstas", "1393951", "3c34c9e1"),
           ("Lockie Ferguson", "493773", "2f9d0389"),
           ("Jerrssis Wadia", "1499149", "6ef38020"),
           ("Mitchell Perry", "1088619", "442461fa"),
           ("Mark Chapman", "438563", "7fa12533"),
           ("Hugo Burdon", "1292752", "309e9b1c"),
           ("Lachlan Bangs", "1295054", None)]


def run(args):
    s3 = boto3.Session(region_name="ap-southeast-2").client("s3")
    feed = json.loads(s3.get_object(Bucket=args.fixture_bucket, Key="fixture-feed/v1/latest.json",
                                    ExpectedBucketOwner="602322433189")["Body"].read())
    match = next((row for row in feed["matches"] if row.get("provider_id") == "1545500"), None)
    if match is None:
        raise ValueError("ST versus AS fixture absent from current feed")
    with urllib.request.urlopen("https://cricsheet.org/register/people.csv", timeout=30) as response:
        register = response.read().decode()
    identities = identity_crosswalk(register, [{"name": name, "provider_id": provider, "cricsheet_id": pid}
                                               for name, provider, pid in PLAYERS])
    evidence = json.loads(Path(args.bbl_evidence).read_bytes())
    if "body" in evidence:
        evidence = json.loads(evidence["body"])
    if evidence.get("competition") != "Big Bash League" or evidence.get("gender") != "male":
        raise ValueError("Men's BBL evidence required")
    observed = {row["player_id"]: row for row in evidence["players"]}
    model_key = "gl_research/runs/bbl/st-as-20261216-v1/incumbent-model.json"
    model_raw = s3.get_object(Bucket="disha11-cricket-data-prod", Key=model_key,
                              ExpectedBucketOwner="602322433189")["Body"].read()
    model_hash = hashlib.sha256(model_raw).hexdigest()
    if model_hash != args.expected_model_sha256:
        raise ValueError("Frozen incumbent checksum mismatch")
    coverage = model_coverage(json.loads(model_raw), {"players": observed}, identities)
    report = {"schema_version": "disha.bbl.st-as.execution-evidence.v1",
              "status": "EXECUTION_BLOCKED_MISSING_VERIFIED_EVIDENCE", "observed_at": feed["observed_at"],
              "fixture": {key: match.get(key) for key in ("provider", "provider_id", "competition", "teams", "start_utc",
                                                            "source_url", "playing_xi", "toss")},
              "canonical_crosswalk": identities,
              "historical_bbl_observations": [{**row, "history": observed.get(row["cricsheet_id"])} for row in identities],
              "model_coverage": coverage, "execution_gate": require_fixture_execution(match, identities, coverage),
              "contest_rank_predictions_enabled": False, "simulations_executed": 0, "actual_execution_count": 0,
              "lineups_saved": 0,
              "hero11_evidence": {"credits": "MISSING", "roles": "MISSING", "scoring_rules": "MISSING",
                                   "yesterday_regression": "NO_AUTHENTICATED_HERO11_RECORDS_FOUND_IN_CONFIGURED_EVIDENCE"},
              "uncertainty": "NO_FIXTURE_DISTRIBUTION_GENERATED; historical player uncertainty only after verified fixture inputs",
              "source_archive_sha256": evidence["source"]["archive_sha256"], "incumbent_model_sha256": model_hash}
    raw = json.dumps(report, indent=2, allow_nan=False).encode() + b"\n"
    key = "gl_research/runs/bbl/st-as-20261216-v1/coverage-and-execution-gate.json"
    response = s3.put_object(Bucket="disha11-cricket-data-prod", Key=key, Body=raw,
                             ExpectedBucketOwner="602322433189", ContentType="application/json",
                             ServerSideEncryption="AES256", IfNoneMatch="*",
                             Tagging="project=DISHA-1.1&scope=BBL&status=BLOCKED")
    if args.output:
        Path(args.output).write_bytes(raw)
    print(json.dumps({"key": key, "version": response.get("VersionId"), "sha256": hashlib.sha256(raw).hexdigest(),
                      "status": report["status"], "resolved": sum(row["status"] == "RESOLVED" for row in identities),
                      "simulations": 0}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture-bucket", default="disha-cricket-evidence-foundation-archive-wcey2ak5ftu1")
    parser.add_argument("--bbl-evidence", required=True)
    parser.add_argument("--expected-model-sha256", default="8f751e0654cba63fa13962a9475495dc343064e286657f9450ace508f66574e5")
    parser.add_argument("--output")
    run(parser.parse_args())
