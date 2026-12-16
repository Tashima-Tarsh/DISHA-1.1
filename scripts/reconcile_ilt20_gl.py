"""Reconcile an immutable ILT20 GL forecast with real post-match evidence.

Requires caller-supplied observed scorecard fantasy points and actual contest
entries. Does not infer platform scoring, opponent teams or rank calibration.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gl_engine.intelligence.ilt20_gl import contest_reconciliation, evaluate_prospective_forecast


def run(args):
    forecast = json.loads(Path(args.forecast).read_bytes())
    observed = json.loads(Path(args.observed).read_bytes())
    if observed.get("schema_version") != "disha.ilt20.gl.observed.v1":
        raise ValueError("Observed ILT20 evidence schema required")
    if observed.get("match_id") != forecast.get("match_id"):
        raise ValueError("Observed match identity mismatch")
    if not isinstance(observed.get("player_points"), dict) or set(observed["player_points"]) != set(forecast.get("player_ids", [])):
        raise ValueError("Observed points must cover every saved forecast player")
    report = {"schema_version": "disha.ilt20.gl.reconciliation.v1",
              "forecast_sha256": hashlib.sha256(Path(args.forecast).read_bytes()).hexdigest(),
              "observed_sha256": hashlib.sha256(Path(args.observed).read_bytes()).hexdigest(),
              "player_validation": evaluate_prospective_forecast(
                  forecast, actual_player_points=observed["player_points"],
                  actual_at=observed["observed_at"], result_source=observed["source"],
                  result_score_version=observed.get("scoring_version")),
              "contest": contest_reconciliation(forecast, observed),
              "status": "OBSERVED_RECONCILIATION_NOT_MODEL_CERTIFICATION", "promotion": False}
    output = Path(args.output)
    if output.exists():
        raise FileExistsError("Reconciliation evidence immutable")
    output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    if args.s3_bucket and args.s3_prefix:
        import boto3
        raw = output.read_bytes()
        response = boto3.Session(region_name="ap-southeast-2").client("s3").put_object(
            Bucket=args.s3_bucket, Key=args.s3_prefix.rstrip("/") + "/reconciliation.json",
            Body=raw, ExpectedBucketOwner="602322433189", ContentType="application/json",
            ServerSideEncryption="AES256", IfNoneMatch="*",
            Metadata={"project": "DISHA-1.1", "scope": "ILT20", "status": "OBSERVED"})
        print(json.dumps({"version": response.get("VersionId"), "sha256": hashlib.sha256(raw).hexdigest()}))
    print(json.dumps({"player": {key: report["player_validation"][key] for key in ("mae", "rmse", "crps", "p10_p90_coverage")},
                      "contest": report["contest"]}, allow_nan=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--forecast", required=True)
    parser.add_argument("--observed", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--s3-bucket")
    parser.add_argument("--s3-prefix")
    args = parser.parse_args()
    if bool(args.s3_bucket) != bool(args.s3_prefix):
        raise ValueError("Both S3 bucket and prefix required")
    run(args)
