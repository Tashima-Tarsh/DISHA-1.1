"""Chronological fantasy-point calibration from real scorecard reconstructions.

Features are recency-weighted prior observations only. The final evaluation is
match/date grouped, and platform/role evidence remains explicitly qualified.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date
import hashlib
import json

import numpy as np


def _prior(rows, cutoff, *, half_life_days=730, population_pseudo=5):
    players, population = defaultdict(list), []
    cutoff_date = date.fromisoformat(cutoff)
    for match in rows:
        day = date.fromisoformat(match["match_date"])
        if day >= cutoff_date:
            continue
        weight = 2 ** (-(cutoff_date - day).days / half_life_days)
        for player_id, points in match["player_points"].items():
            players[player_id].append((points, weight))
            population.append((points, weight))
    if not population:
        raise ValueError("No pre-cutoff fantasy evidence")
    values, weights = np.asarray(population).T
    mean = float(np.average(values, weights=weights))
    return players, mean, population_pseudo


def fit(rows, *, calibration_end: str, half_life_days=730, population_pseudo=5):
    """Fit one global regularized player-mean correction on earlier matches only."""
    train = [m for m in rows if m["match_date"] < calibration_end]
    if not train:
        raise ValueError("Chronological calibration rows required")
    players, mean, pseudo = _prior(train, calibration_end, half_life_days=half_life_days,
                                   population_pseudo=population_pseudo)
    residuals = []
    for match in train:
        for pid, actual in match["player_points"].items():
            observations = players.get(pid, [])
            if observations:
                values, weights = np.asarray(observations).T
                estimate = (float(values @ weights) + pseudo * mean) / (weights.sum() + pseudo)
            else:
                estimate = mean
            residuals.append(actual - estimate)
    # A median correction is robust to occasional exceptional fantasy scores.
    correction = float(np.median(residuals))
    raw = json.dumps({"calibration_end": calibration_end, "half_life_days": half_life_days,
                      "population_pseudo_appearances": pseudo, "global_residual_correction": correction,
                      "population_mean": mean, "calibration_matches": len(train)}, sort_keys=True).encode()
    return {"schema": "disha.fantasy-calibration.v1", "parameters": json.loads(raw),
            "artifact_sha256": hashlib.sha256(raw).hexdigest()}


def predict(artifact, rows, *, before: str):
    players, mean, pseudo = _prior(rows, before,
        half_life_days=artifact["parameters"]["half_life_days"],
        population_pseudo=artifact["parameters"]["population_pseudo_appearances"])
    correction = artifact["parameters"]["global_residual_correction"]
    estimates = {}
    for match in rows:
        if match["match_date"] >= before:
            continue
        for pid in match["player_points"]:
            observations = players.get(pid, [])
            if observations:
                values, weights = np.asarray(observations).T
                estimate = (float(values @ weights) + pseudo * mean) / (weights.sum() + pseudo)
            else:
                estimate = mean
            estimates[(match["match_id"], pid)] = max(0.0, estimate + correction)
    return estimates


def evaluate(rows, artifact, *, test_start: str):
    """Evaluate only after the training cutoff; expose incumbents and limitations."""
    test = [m for m in rows if m["match_date"] >= test_start]
    if not test:
        raise ValueError("Chronological test matches required")
    prior = predict(artifact, rows, before=test_start)
    metrics = defaultdict(list)
    for match in test:
        for pid, actual in match["player_points"].items():
            raw = prior.get((match["match_id"], pid), max(0.0, artifact["parameters"]["population_mean"] + artifact["parameters"]["global_residual_correction"]))
            metrics["candidate_error"].append(abs(actual - raw))
            metrics["actual"].append(actual)
            observations = [m for m in rows if m["match_date"] < test_start and pid in m["player_points"]]
            if observations:
                latest = max(observations, key=lambda m: m["match_date"])
                baseline = latest["player_points"][pid]
            else:
                baseline = float(np.mean([x for m in rows if m["match_date"] < test_start for x in m["player_points"].values()]))
            metrics["last_match_baseline_error"].append(abs(actual - baseline))
            metrics["global_mean_baseline_error"].append(abs(actual - artifact["parameters"]["population_mean"]))
    if not metrics["candidate_error"]:
        raise ValueError("No held-out player points")
    return {"test_matches": len(test), "test_player_rows": len(metrics["candidate_error"]),
            "candidate_mae": float(np.mean(metrics["candidate_error"])),
            "last_match_baseline_mae": float(np.mean(metrics["last_match_baseline_error"])),
            "global_mean_baseline_mae": float(np.mean(metrics["global_mean_baseline_error"])),
            "actual_mean_points": float(np.mean(metrics["actual"])),
            "candidate_beats_last_match": bool(np.mean(metrics["candidate_error"]) < np.mean(metrics["last_match_baseline_error"])),
            "candidate_beats_global_mean": bool(np.mean(metrics["candidate_error"]) < np.mean(metrics["global_mean_baseline_error"])),
            "reconstructed_not_official_platform_ground_truth": True}


def train_evaluate(rows, *, calibration_end: str, test_start: str | None = None):
    if test_start is None:
        test_start = calibration_end
    if any(m["match_date"] >= calibration_end for m in rows if m["match_date"] < test_start):
        raise ValueError("Calibration/test date boundary overlap")
    artifact = fit(rows, calibration_end=calibration_end)
    return {"artifact": artifact, "evaluation": evaluate(rows, artifact, test_start=test_start),
            "production_eligible": False, "independent_platform_verification_required": True}
