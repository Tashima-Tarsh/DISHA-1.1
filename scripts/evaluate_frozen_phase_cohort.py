"""Evaluate frozen phase ratios on chronological delivery cohorts.

No model fitting or feature selection occurs here. Match-level paired uncertainty
is reported for the original versus adjusted delivery probabilities.
"""
import argparse
from collections import defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import numpy as np

from gl_engine.intelligence.delivery import OUTCOMES, WICKET, _documents, _eligible, _features, _probabilities, _metrics, classify, format_phase
from gl_engine.intelligence.evaluation import match_bootstrap_log_loss
from gl_engine.intelligence.delivery import load_model



def vectorize(model, feature_names, features):
    positions = {name: i for i, name in enumerate(feature_names)}
    row = np.zeros(len(feature_names))
    for key, value in features.items():
        name = key + "=" + value if isinstance(value, str) else key
        if name in positions:
            row[positions[name]] = 1.0 if isinstance(value, str) else float(value)
    return row


def _bootstrap_metrics(baseline, adjusted, labels, groups, seed=42, repetitions=1000):
    rng = np.random.default_rng(seed)
    unique = sorted(set(groups))
    indices = {group: np.flatnonzero(np.asarray(groups) == group) for group in unique}
    differences = []
    briers = []
    for _ in range(repetitions):
        selected = rng.choice(unique, len(unique), replace=True)
        index = np.concatenate([indices[group] for group in selected])
        differences.append(-np.log(np.clip(adjusted[index, labels[index]], 1e-15, 1)).mean()
                           + np.log(np.clip(baseline[index, labels[index]], 1e-15, 1)).mean())
        eye = np.eye(len(OUTCOMES))[labels[index]]
        briers.append(np.square(adjusted[index] - eye).sum(axis=1).mean()
                      - np.square(baseline[index] - eye).sum(axis=1).mean())
    return {"log_loss_difference_ci95": [float(np.quantile(differences, .025)), float(np.quantile(differences, .975))],
            "brier_difference_ci95": [float(np.quantile(briers, .025)), float(np.quantile(briers, .975))]}


def evaluate(model_dir, phase_path, source, *, start, end, gender, match_format, seed=42, limit_matches=None):
    phase = json.loads(Path(phase_path).read_bytes())
    record = phase[match_format]
    model = load_model(Path(model_dir) / "male.json") if match_format == "T20" else load_model(Path(model_dir) / "male-ODI.json")
    feature_names = model.artifact["features"]
    if hashlib.sha256((Path(model_dir) / ("male.json" if match_format == "T20" else "male-ODI.json")).read_bytes()).hexdigest() != record["model_sha256"]:
        raise ValueError("Model binding mismatch")
    rows = []
    excluded = defaultdict(int)
    for mid, raw in _documents(source):
        document = json.loads(raw)
        info = document["info"]
        if not _eligible(info, gender, match_format):
            excluded["format_or_conditions"] += 1
            continue
        if match_format == "T20" and info.get("event", {}).get("name") != "International League T20":
            continue
        day = max(info["dates"])
        if day < start or day >= end:
            continue
        people = info["registry"]["people"]
        for innings_index, innings in enumerate(document["innings"], 1):
            if innings.get("super_over"):
                continue
            free_hit = False
            for over in innings["overs"]:
                free_hit = False
                phase_name = format_phase(over["over"], match_format)
                for delivery in over["deliveries"]:
                    outcome = classify(delivery)
                    context = {"venue": info.get("venue"), "innings": innings_index} if model.contextual else {}
                    if outcome is not None:
                        rows.append({"match_id": mid, "phase": phase_name,
                                     "x": _features(people[delivery["batter"]], people[delivery["bowler"]], phase_name, free_hit, **context),
                                     "y": OUTCOMES.index(outcome), "free_hit": free_hit})
                    free_hit = "noballs" in delivery.get("extras", {}) or (free_hit and "wides" in delivery.get("extras", {}))
        if limit_matches is not None and len({row["match_id"] for row in rows}) >= limit_matches:
            break
    if not rows:
        raise ValueError("No eligible chronological deliveries")
    feature_vectors = np.asarray([vectorize(model, feature_names, row["x"]) for row in rows])
    y = np.asarray([row["y"] for row in rows])
    free_hits = [row["free_hit"] for row in rows]
    matrix = feature_vectors @ model.coef.T + model.intercept
    original = _probabilities(matrix, free_hits, model.temperature)
    adjusted = original.copy()
    for phase_name in ("POWERPLAY", "MIDDLE", "DEATH"):
        mask = np.asarray([row["phase"] == phase_name for row in rows])
        adjusted[mask] *= np.asarray(record["phase"][phase_name]["ratio"])
        adjusted[mask] /= adjusted[mask].sum(axis=1, keepdims=True)
    if free_hits:
        adjusted[np.asarray(free_hits), WICKET] = 0.0
        adjusted /= adjusted.sum(axis=1, keepdims=True)
    result = {"status": "FROZEN_PHASE_RETROSPECTIVE_EVALUATION_NOT_INDEPENDENT_CONFIRMATION",
              "cohort": {"start": start, "end": end, "gender": gender, "format": match_format},
              "matches": len({row["match_id"] for row in rows}), "deliveries": len(rows),
              "original": _metrics(original, y), "adjusted": _metrics(adjusted, y),
              "paired_match_bootstrap": _bootstrap_metrics(original, adjusted, y, [row["match_id"] for row in rows], seed=seed),
              "excluded": dict(excluded), "fit_on_this_cohort": False,
              "model_sha256": record["model_sha256"], "promotion": False}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--phase", required=True)
    parser.add_argument("--source", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--gender", default="male")
    parser.add_argument("--format", required=True, choices=["T20", "ODI"])
    parser.add_argument("--output", required=True)
    parser.add_argument("--limit-matches", type=int)
    args = parser.parse_args()
    result = evaluate(args.model_dir, args.phase, args.source, start=args.start, end=args.end,
                      gender=args.gender, match_format=args.format, limit_matches=args.limit_matches)
    Path(args.output).open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
