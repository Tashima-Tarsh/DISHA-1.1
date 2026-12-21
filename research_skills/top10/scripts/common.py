"""Shared, deterministic experiment inputs for the top-ten research evaluation."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd

TARGETS = ["bat_balls", "bowl_legal_balls", "runs", "wickets", "fielding_points",
           "points_if_nonbowler", "points_if_bowler", "observed_bat_entry"]
FEATURES = os.environ.get("DISHA_TOP10_FEATURES", "/opt/disha-training/opportunity-v2-20261221-starting-xi/out/player-match-features.parquet")
CANDIDATE = os.environ.get("DISHA_TOP10_CANDIDATE", "/opt/disha-training/opportunity-v2-20261221-starting-xi/out/candidate.json")
DELIVERIES = os.environ.get("DISHA_TOP10_DELIVERIES", "/opt/disha-training/deliveries-t20-odi.parquet")
MATCH_INDEX = os.environ.get("DISHA_TOP10_MATCH_INDEX", "/opt/disha-training/canonical-index-20261221-XZHgFj/match-index.parquet")
RESULTS = Path(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results"))


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def provenance():
    return {
        "feature_sha256": sha(FEATURES),
        "candidate_sha256": sha(CANDIDATE),
        "delivery_sha256": sha(DELIVERIES),
        "match_index_sha256": sha(MATCH_INDEX),
        "kdense_source_revision": "e4e38c16181e688f379e7fbe287a9fae882b447d",
        "active_production_binding": False,
    }


def save(name, report):
    RESULTS.mkdir(parents=True, exist_ok=True)
    (RESULTS / (name + ".json")).write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"report": name, "status": report.get("status")}, indent=2), flush=True)


def cohort_rows(cohort, *, test_limit=None):
    frame = pd.read_parquet(FEATURES)
    frame = frame[frame.cohort == cohort].copy()
    dates = frame.date.to_numpy()
    masks = {
        "train": dates < "2025-01-01",
        "calibration": (dates >= "2025-01-01") & (dates < "2026-01-01"),
        "test": dates >= "2026-01-01",
    }
    if test_limit:
        test_ids = sorted(frame.loc[masks["test"], "match_id"].unique())[:test_limit]
        masks["test"] &= frame.match_id.isin(test_ids).to_numpy()
    return frame, masks


def point_targets(frame, mask):
    return frame.loc[mask, ["actual_points_if_nonbowler", "actual_points_if_bowler"]].to_numpy(dtype=float)


def pure_prediction(model, frame, mask):
    names = model["feature_names"]
    x = frame.loc[mask, names].to_numpy(dtype=float)
    scaled = (x - model["scaler_mean"]) / model["scaler_scale"]
    return scaled @ np.asarray(model["coef"]).T + model["intercept"]


def baseline_prediction(frame, mask):
    return frame.loc[mask, ["recent10_points_if_nonbowler", "recent10_points_if_bowler"]].to_numpy(dtype=float)


def clip_points(pred):
    return np.maximum(np.asarray(pred, dtype=float), 0)


def incumbent_predictions(candidate, cohort, frame, mask):
    from v2_reference import reference_predictions
    return reference_predictions(frame.loc[mask], candidate, cohort)


def metric(y, pred):
    error = np.asarray(pred) - np.asarray(y)
    return {
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(np.square(error).mean())),
        "bias": float(error.mean()),
    }
