"""Scheduled, bounded drift monitoring for the AWS research evidence store."""
import datetime
import hashlib
import json
import os

from gl_engine.intelligence.statistical_analysis import analysis_report


def evaluate_monitor(reference, candidate, *, psi_threshold=0.25, ks_alpha=0.01):
    if not 0 < psi_threshold < 10 or not 0 < ks_alpha < 1:
        raise ValueError("Invalid drift alert thresholds")
    report = analysis_report(reference, candidate)
    alerts = []
    for index, (ks, psi) in enumerate(zip(report["features"], report["psi"])):
        if ks["reject_equal_distribution"] and ks["p_value"] < ks_alpha:
            alerts.append({"feature_index": index, "type": "KS_DISTRIBUTION_SHIFT", "p_value": ks["p_value"]})
        if psi.get("psi") is not None and psi["psi"] >= psi_threshold:
            alerts.append({"feature_index": index, "type": "PSI_THRESHOLD_EXCEEDED", "psi": psi["psi"]})
    report["alerts"] = alerts
    report["alert_status"] = "DRIFT_DETECTED" if alerts else "NORMAL"
    report["thresholds"] = {"psi": psi_threshold, "ks_alpha": ks_alpha}
    return report


def handler(event, context, *, s3=None, sns=None, now=None):
    """Process a precomputed reference/candidate window, never arbitrary user data."""
    import boto3
    s3 = s3 or boto3.client("s3")
    bucket = event["bucket"]
    reference_key, candidate_key = event["reference_key"], event["candidate_key"]
    if not all(isinstance(value, str) and value.startswith("gl_research/") and ".." not in value
               for value in (reference_key, candidate_key)):
        raise ValueError("Invalid monitor input keys")
    reference = json.loads(s3.get_object(Bucket=bucket, Key=reference_key)["Body"].read())
    candidate = json.loads(s3.get_object(Bucket=bucket, Key=candidate_key)["Body"].read())
    if not isinstance(reference, list) or not isinstance(candidate, list) or not reference or not candidate:
        raise ValueError("Nonempty reference and candidate windows required")
    width = len(reference[0]) if reference[0] else 0
    if not width or any(len(row) != width for row in reference + candidate):
        raise ValueError("Aligned feature windows required")
    report = evaluate_monitor(reference, candidate,
                              psi_threshold=float(event.get("psi_threshold", os.environ.get("DRIFT_PSI_THRESHOLD", "0.25"))),
                              ks_alpha=float(event.get("ks_alpha", os.environ.get("DRIFT_KS_ALPHA", "0.01"))))
    timestamp = (now or datetime.datetime.now(datetime.timezone.utc)).isoformat()
    report.update({"status": "SCHEDULED_DISTRIBUTION_MONITOR_NOT_MODEL_VALIDATION",
                   "timestamp_utc": timestamp, "reference_key": reference_key, "candidate_key": candidate_key,
                   "reference_sha256": hashlib.sha256(json.dumps(reference, sort_keys=True).encode()).hexdigest(),
                   "candidate_sha256": hashlib.sha256(json.dumps(candidate, sort_keys=True).encode()).hexdigest()})
    day = timestamp[:10].replace("-", "")
    key = f"gl_research/drift_monitors/{day}/{timestamp.replace(':', '').replace('+00:00', 'Z')}.json"
    s3.put_object(Bucket=bucket, Key=key, Body=json.dumps(report, allow_nan=False).encode(),
                  ContentType="application/json", IfNoneMatch="*")
    if report["alerts"] and event.get("sns_topic_arn"):
        (sns or boto3.client("sns")).publish(TopicArn=event["sns_topic_arn"],
            Subject="DISHA research distribution alert",
            Message=json.dumps({"status": report["alert_status"], "artifact_key": key,
                                "alerts": report["alerts"], "timestamp_utc": timestamp}))
    return {"status": report["alert_status"], "artifact_key": key, "alerts": report["alerts"]}


def verify_registry_consistency(registry_path, base_dir):
    """GitHub-artifact parity check: every registry entry with a sha256 must
    match the artifact on disk; missing files are reported, never passed."""
    import hashlib, json
    from pathlib import Path
    reg = json.loads(Path(registry_path).read_text())
    entries = reg if isinstance(reg, list) else reg.get("models", reg.get("artifacts", []))
    if isinstance(entries, dict):
        entries = list(entries.values())
    checked, missing, mismatched = 0, [], []
    for e in entries if isinstance(entries, list) else []:
        if not isinstance(e, dict):
            continue
        path = e.get("path") or e.get("artifact") or e.get("file")
        if not path:
            continue
        fp = Path(base_dir) / path
        if not fp.exists():
            missing.append(path); continue
        checked += 1
        want = e.get("sha256") or e.get("archive_sha256")
        if want and hashlib.sha256(fp.read_bytes()).hexdigest() != want:
            mismatched.append(path)
    return {"checked": checked, "missing": missing, "mismatched": mismatched,
            "status": "CONSISTENT" if not missing and not mismatched else "INCONSISTENCIES_FOUND"}
