"""Read-only, schema-validated research diagnostics from immutable S3 artifacts."""
import hashlib
import json
import time

_CACHE = {}
_CACHE_SECONDS = 60


def _digest(document):
    return hashlib.sha256(json.dumps(document, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def validate_artifact(document, kind):
    if not isinstance(document, dict) or not isinstance(document.get("status"), str):
        raise ValueError("Diagnostic artifact status required")
    if kind == "explainability":
        required = {"shap_shape", "feature_effects", "model_sha256", "sample_sha256"}
        if not required <= document.keys() or len(document["shap_shape"]) != 3:
            raise ValueError("Invalid SHAP evidence schema")
        if not isinstance(document["feature_effects"], list) or any(
                not isinstance(row, dict) or not isinstance(row.get("feature"), str)
                or not isinstance(row.get("mean_abs_shap"), (int, float)) for row in document["feature_effects"]):
            raise ValueError("Invalid SHAP feature effects")
    elif kind == "calibration":
        if not isinstance(document.get("partitions"), dict) or not isinstance(document.get("uncalibrated"), dict) or not isinstance(document.get("calibrated"), dict):
            raise ValueError("Invalid calibration evidence schema")
    elif kind in {"pca", "drift"}:
        if kind == "pca" and not isinstance(document.get("explained_variance_ratio"), list):
            raise ValueError("Invalid PCA evidence schema")
        if kind == "drift" and not isinstance(document.get("features"), list):
            raise ValueError("Invalid drift evidence schema")
    else:
        raise ValueError("Unsupported diagnostic artifact")
    return document


def load_artifact(s3, bucket, key, kind, *, now=None):
    if not isinstance(key, str) or not key.startswith("gl_research/") or ".." in key or not key.endswith(".json"):
        raise ValueError("Invalid diagnostic artifact key")
    now = time.time() if now is None else now
    cached = _CACHE.get((bucket, key, kind))
    if cached and now - cached[0] < _CACHE_SECONDS:
        return cached[1]
    raw = s3.get_object(Bucket=bucket, Key=key)["Body"].read()
    document = validate_artifact(json.loads(raw), kind)
    result = {"status": "RESEARCH_EVIDENCE_NOT_CERTIFICATION", "kind": kind,
              "artifact_key": key, "artifact_sha256": hashlib.sha256(raw).hexdigest(),
              "evidence_sha256": _digest(document), "document": document}
    _CACHE[(bucket, key, kind)] = (now, result)
    return result


def clear_cache():
    _CACHE.clear()


def latest_artifact(s3, bucket, kind):
    filenames = {"explainability": "lightgbm-shap-evidence.json", "pca": "pca-evidence.json",
                 "drift": "drift-evidence.json", "calibration": "lightgbm-calibration-evidence.json"}
    prefix = "gl_research/quality_audits/"
    filename = filenames[kind]
    keys = (item["Key"] for page in s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
            for item in page.get("Contents", []))
    key = max((key for key in keys if key.startswith(prefix) and key.endswith("/" + filename)
               and len(key.split("/")) == 4 and len(key.split("/")[2]) == 8 and key.split("/")[2].isdigit()), default=None)
    if not key:
        raise ValueError("No dated diagnostic evidence for " + kind)
    return load_artifact(s3, bucket, key, kind)
