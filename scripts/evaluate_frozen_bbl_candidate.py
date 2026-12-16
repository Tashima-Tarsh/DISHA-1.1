"""Evaluate a frozen BBL delivery candidate without fitting or tuning.

The candidate model must be supplied as an immutable JSON artifact from the
predeclared untouched-candidate experiment. This script only recomputes its
predictions on a new, strictly post-selection archive. No coefficient or
temperature fitting occurs here.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

from gl_engine.intelligence.delivery import OUTCOMES, _documents, _eligible, _features, _metrics, _probabilities, classify, format_phase
from gl_engine.intelligence.evaluation import match_bootstrap_log_loss


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()



def frozen_candidate_rows(artifact):
    if not isinstance(artifact, dict) or not isinstance(artifact.get("frozen_model"), dict):
        raise ValueError("Immutable frozen candidate artifact required")
    model = artifact["frozen_model"]
    names = model["features"]
    if len(names) != len(set(names)) or len(model["classes"]) != len(OUTCOMES):
        raise ValueError("Frozen feature/class contract invalid")
    coefficients = np.asarray(model["coef"], dtype=float)
    intercept = np.asarray(model["intercept"], dtype=float)
    if coefficients.shape != (len(OUTCOMES), len(names)) or intercept.shape != (len(OUTCOMES),):
        raise ValueError("Frozen coefficient shape mismatch")
    if not np.isfinite(coefficients).all() or not np.isfinite(intercept).all():
        raise ValueError("Nonfinite frozen coefficients")
    if model["classes"] != list(range(len(OUTCOMES))):
        raise ValueError("Frozen classes must retain delivery event order")
    return model, names, coefficients, intercept


def frozen_vector(features, names):
    """Reproduce DictVectorizer's categorical and numeric feature contract."""
    positions = {name: i for i, name in enumerate(names)}
    row = np.zeros(len(names))
    for key, value in features.items():
        if isinstance(value, str):
            name = key + "=" + value
            if name in positions:
                row[positions[name]] = 1.0
        else:
            if key not in positions:
                raise ValueError("Frozen numeric feature missing: " + key)
            row[positions[key]] = float(value)
    return row


def evaluate(source, artifact, *, selection_end="2025-12-01", seed=42, repetitions=2000):
    model, names, coefficients, intercept = frozen_candidate_rows(artifact)
    baseline_counts = artifact.get("training_outcome_counts")
    frozen_baseline = artifact.get("frequency_baseline_log_loss")
    frozen_uncertainty = artifact.get("match_cluster_uncertainty")
    if baseline_counts is not None:
        if len(baseline_counts) != len(OUTCOMES) or any(type(value) is not int or value < 0 for value in baseline_counts):
            raise ValueError("Invalid pre-confirmation outcome frequencies")
    positions = {name: i for i, name in enumerate(names)}
    rows = []
    excluded = []
    considered = []
    digest = hashlib.sha256()
    for match_id, raw in _documents(source):
        document = json.loads(raw)
        info = document["info"]
        if not _eligible(info, "male", "T20"):
            excluded.append({"match_id": match_id, "reason": "INELIGIBLE_COHORT"})
            continue
        if max(info["dates"]) < selection_end:
            continue
        considered.append(match_id)
        digest.update(match_id.encode() + b"\0" + hashlib.sha256(raw).digest())
        try:
            registry = info["registry"]["people"]
            free_hit = False
            before = len(rows)
            for innings in document["innings"]:
                if innings.get("super_over"):
                    continue
                for over in innings["overs"]:
                    for delivery in over["deliveries"]:
                        outcome = classify(delivery)
                        extras = delivery.get("extras", {})
                        if outcome is None or (free_hit and outcome == "WICKET"):
                            pass
                        else:
                            features = _features(registry[delivery["batter"]], registry[delivery["bowler"]],
                                                 format_phase(over["over"], "T20"), free_hit)
                            row = frozen_vector(features, names)
                            rows.append({"match_id": match_id, "x": row,
                                         "y": OUTCOMES.index(outcome), "free_hit": free_hit})
                        free_hit = "noballs" in extras or (free_hit and "wides" in extras)
        except (KeyError, ValueError) as exc:
            excluded.append({"match_id": match_id, "reason": str(exc)})
        if len(rows) == before:
            excluded.append({"match_id": match_id, "reason": "NO_VALID_DELIVERIES"})
    if not rows:
        raise ValueError("No post-selection BBL deliveries available; considered=" + str(len(considered)) + "; excluded=" + json.dumps(excluded[-20:]))
    matrix = np.asarray([row.pop("x") for row in rows])
    labels = np.asarray([row["y"] for row in rows])
    free_hits = [row["free_hit"] for row in rows]
    matches = [row["match_id"] for row in rows]
    probabilities = _probabilities(matrix @ coefficients.T + intercept, free_hits, model["temperature"])
    counts = np.asarray(baseline_counts if baseline_counts is not None else np.bincount(labels, minlength=len(OUTCOMES)))
    baseline = _probabilities(np.tile(np.log(counts), (len(labels), 1)), free_hits, 1.0)
    result = {"status": "FROZEN_CANDIDATE_EVALUATION_NOT_PROMOTION",
              "candidate_sha256": hashlib.sha256(json.dumps(model, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
              "selection_end": selection_end, "source_digest": digest.hexdigest(),
              "matches": len(set(matches)), "deliveries": len(labels), "excluded": excluded,
              "candidate": _metrics(probabilities, labels),
              "test_frequency_baseline_log_loss": _metrics(baseline, labels)["log_loss"] if baseline_counts is not None else frozen_baseline,
              "baseline_scope": "PRE_CONFIRMATION_TRAIN_FREQUENCIES" if baseline_counts is not None else "FROZEN_ORIGINAL_TRAIN_BASELINE_NOT_RECOMPUTED",
              "original_uncertainty": frozen_uncertainty,
              "candidate_vs_baseline": match_bootstrap_log_loss(probabilities, labels, matches, baseline,
                                                                seed=seed, repetitions=repetitions) if baseline_counts is not None else frozen_uncertainty,
              "promotion": False}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    artifact = json.loads(Path(args.candidate).read_bytes())
    result = evaluate(args.source, artifact)
    Path(args.output).open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
