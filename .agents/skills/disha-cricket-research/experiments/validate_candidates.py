"""Immutable restore-and-score of existing AutoGluon candidates.

No fitting occurs. Frozen train/calibration/test rows and model artifacts are used only
for restoration, calibration and comparison. Output is a research record, not promotion.
"""
import hashlib
import json
import os
import shutil
import tarfile

import numpy as np
import pandas as pd
from autogluon.tabular import TabularPredictor

from gl_engine.intelligence.evaluation import match_bootstrap_log_loss

BUCKET = "disha11-cricket-data-prod"
ROOT = "/opt/disha-training/var/experiments/candidate-restoration-20261213-v3"
META = ["match_id", "date", "format", "competition", "innings", "over", "ball", "phase", "batting_team", "bowling_team", "toss_winner", "toss_decision", "batter", "bowler"]
FORMATS = {
    "T20": {"sha": "42b9f21ae14638224f2cf83f421b56950eff9095ee7acb828981a50507b66ad8", "key": "models/t20/autogluon/model.tar.gz", "directory": "t20_autogluon", "log_loss": 1.506648302078247, "brier": 0.7067899107933044, "artifact_sha256": "d1727a61f509b48c0386c73d220e10db6cab91ee9ffa26b0208f96fe6c039c01"},
    "ODI": {"sha": "f24ab707cd30a69a88d9c8296b66ecfd3096131f8fdaf199f6cd6a89625a2bcd", "key": "models/odi/autogluon/ag-20261211_080544.tar.gz", "directory": "ag-20261211_080544", "log_loss": 1.2717783451080322, "brier": 0.6191042511340019, "artifact_sha256": "3c99cc16d0ca13735074a7b3ff9fd14afa8baf7bc41bd38970927303bac1fbe4"},
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def temperature(cal_prob, cal_labels):
    best = (1.0, -np.log(np.clip(cal_prob[np.arange(len(cal_labels)), cal_labels], 1e-15, 1.0)).mean())
    for value in (0.5, 0.7, 0.85, 1.0, 1.15, 1.3, 1.5, 2.0, 3.0):
        scaled = np.exp(np.log(np.clip(cal_prob, 1e-12, 1.0)) / value)
        scaled /= scaled.sum(axis=1, keepdims=True)
        loss = -np.log(np.clip(scaled[np.arange(len(cal_labels)), cal_labels], 1e-15, 1.0)).mean()
        if loss < best[1]:
            best = (value, loss)
    return best


def restore(s3, spec, directory):
    os.makedirs(directory, exist_ok=True)
    archive = os.path.join(directory, "model.tar.gz")
    s3.download_file(BUCKET, spec["key"], archive)
    checksum = sha256(archive)
    if checksum != spec["artifact_sha256"]:
        raise ValueError("Restored artifact digest differs from independently recovered candidate")
    with tarfile.open(archive, "r:gz") as tar:
        for member in tar.getmembers():
            path = os.path.realpath(os.path.join(directory, member.name))
            if os.path.commonpath([os.path.realpath(directory), path]) != os.path.realpath(directory):
                raise ValueError("Unsafe archive member")
        tar.extractall(directory)
    return checksum


def evaluate(name, spec, s3):
    data_path = f"/opt/disha-training/{name.lower()}_delivery_features.parquet"
    assert sha256(data_path) == spec["sha"]
    frame = pd.read_parquet(data_path)
    feature_cols = [c for c in frame.columns if c not in META + ["target"]]
    train = frame[frame["date"] <= "2023-12-31"]
    calibration = frame[(frame["date"] > "2023-12-31") & (frame["date"] <= "2024-12-31")]
    test = frame[frame["date"] > "2024-12-31"]
    from sklearn.preprocessing import LabelEncoder
    label_encoder = LabelEncoder()
    train_labels = label_encoder.fit_transform(train["target"].to_numpy())
    labels = label_encoder.transform(calibration["target"].to_numpy())
    test_labels = label_encoder.transform(test["target"].to_numpy())
    classes = label_encoder.classes_.tolist()
    counts = np.bincount(train_labels, minlength=len(classes))
    baseline = np.tile(counts / counts.sum(), (len(test_labels), 1))
    checksum = restore(s3, spec, os.path.join(ROOT, name))
    predictor = TabularPredictor.load(os.path.join(ROOT, name, spec["directory"]))
    cal_probs = predictor.predict_proba(calibration[feature_cols])[classes].to_numpy()
    test_probs = predictor.predict_proba(test[feature_cols])[classes].to_numpy()
    temp, cal_loss = temperature(cal_probs, labels)
    scaled = np.exp(np.log(np.clip(test_probs, 1e-12, 1.0)) / temp)
    scaled /= scaled.sum(axis=1, keepdims=True)
    rows = np.arange(len(test_labels))
    log_loss = float(-np.log(np.clip(scaled[rows, test_labels], 1e-15, 1.0)).mean())
    uncalibrated = float(-np.log(np.clip(test_probs[rows, test_labels], 1e-15, 1.0)).mean())
    one_hot = np.zeros_like(scaled)
    one_hot[rows, test_labels] = 1.0
    brier = float(np.square(scaled - one_hot).sum(axis=1).mean())
    metrics_match = abs(log_loss - spec["log_loss"]) < 1e-8 and abs(brier - spec["brier"]) < 1e-7
    if not metrics_match:
        raise ValueError(f"Restored candidate {name} differs: log_loss={log_loss}, brier={brier}, recorded_log_loss={spec['log_loss']}, recorded_brier={spec['brier']}")
    return {
        "format": name, "restore_verified": checksum == spec["artifact_sha256"], "model_artifact_sha256": checksum,
        "dataset_sha256": spec["sha"], "test_deliveries": len(test),
        "test_matches": int(test["match_id"].nunique()), "log_loss": log_loss,
        "uncalibrated_log_loss": uncalibrated,
        "brier_multiclass": float(np.square(scaled - one_hot).sum(axis=1).mean()),
        "frequency_baseline_log_loss": float(-np.log(np.clip(baseline[rows, test_labels], 1e-15, 1.0)).mean()),
        "temperature": temp, "calibration_temperature_log_loss": float(cal_loss),
        "recorded_log_loss": spec["log_loss"], "recorded_brier": spec["brier"],
        "recorded_metrics_match": metrics_match,
        "match_cluster_uncertainty": match_bootstrap_log_loss(scaled, test_labels, test["match_id"].to_numpy(), baseline, seed=42, repetitions=2000),
        "scope": "Frozen chronological test candidate comparison, not production promotion",
    }


def main():
    import boto3
    s3 = boto3.client("s3")
    os.makedirs(ROOT, exist_ok=True)
    result = {name: evaluate(name, spec, s3) for name, spec in FORMATS.items()}
    result["protocol"] = {"seed": 42, "repetitions": 2000, "models_retrained": False, "production_promotion": False}
    path = os.path.join(ROOT, "candidate-restoration-report.json")
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
