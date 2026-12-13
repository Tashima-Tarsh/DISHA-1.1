"""One-factor BBL regularization experiment on immutable chronological data.

Only C changes from the incumbent's training recipe. All probabilities and confidence
intervals are computed before comparison; the incumbent is never overwritten.
"""
import hashlib
import json
import os
import time
from datetime import date

import numpy as np
from scipy.optimize import minimize_scalar
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression

from gl_engine.intelligence.delivery import OUTCOMES, _documents, _eligible, _features, _metrics, _probabilities, classify, format_phase
from gl_engine.intelligence.evaluation import match_bootstrap_log_loss

SOURCE = "/opt/disha-training/disha-data/raw/bbl"
INCUMBENT = "/opt/disha-training/var/bbl/male.json"
OUTPUT = "/opt/disha-training/var/experiments/bbl-regularization-20261213-v4"


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def fit_temperature(logits, labels, free_hits):
    def objective(log_t):
        return _metrics(_probabilities(logits, free_hits, np.exp(log_t)), labels)["log_loss"]
    result = minimize_scalar(objective, bounds=(-3., 3.), method="bounded")
    if not result.success:
        raise RuntimeError("Temperature fit failed")
    return float(np.exp(result.x)) if result.fun < objective(0.) else 1.0


def frozen_rows():
    incumbent = json.load(open(INCUMBENT, encoding="utf-8"))
    a, b = date.fromisoformat(incumbent["train_end"]), date.fromisoformat(incumbent["calibration_end"])
    rows = {key: {"X": [], "y": [], "matches": [], "free_hits": [], "ids": set()} for key in ("train", "calibration", "test")}
    seen = set()
    digest = hashlib.sha256()
    for match_id, raw in _documents(SOURCE):
        doc = json.loads(raw)
        info = doc["info"]
        if not _eligible(info, "male", "T20"):
            continue
        if match_id in seen:
            raise ValueError("Duplicate match ID")
        seen.add(match_id)
        first, final = min(date.fromisoformat(d) for d in info["dates"]), max(date.fromisoformat(d) for d in info["dates"])
        if first < a <= final or first < b <= final:
            continue
        split = "train" if final < a else "calibration" if final < b else "test"
        rows[split]["ids"].add(match_id)
        digest.update(match_id.encode() + b"\0" + hashlib.sha256(raw).digest())
        for inning_number, innings in enumerate(doc["innings"], 1):
            if innings.get("super_over"):
                continue
            free_hit = False
            for over in innings["overs"]:
                for row in over["deliveries"]:
                    outcome = classify(row)
                    extra = row.get("extras", {})
                    if outcome is None or (free_hit and outcome == "WICKET"):
                        pass
                    else:
                        rows[split]["X"].append(_features(info["registry"]["people"][row["batter"]], info["registry"]["people"][row["bowler"]], format_phase(over["over"], "T20"), free_hit))
                        rows[split]["y"].append(OUTCOMES.index(outcome))
                        rows[split]["matches"].append(match_id)
                        rows[split]["free_hits"].append(free_hit)
                    free_hit = "noballs" in extra or (free_hit and "wides" in extra)
    assert digest.hexdigest() == incumbent["archive_sha256"]
    assert {k: len(v["y"]) for k, v in rows.items()} == incumbent["counts"]
    assert {k: len(v["ids"]) for k, v in rows.items()} == incumbent["match_counts"]
    return incumbent, rows


def main():
    start = time.monotonic()
    incumbent, rows = frozen_rows()
    os.makedirs(OUTPUT, exist_ok=False)
    encoder = DictVectorizer()
    train_x = encoder.fit_transform(rows["train"]["X"])
    assert encoder.get_feature_names_out().tolist() == incumbent["features"]
    labels = {key: np.asarray(value["y"], dtype=int) for key, value in rows.items()}
    counts = np.bincount(labels["train"], minlength=len(OUTCOMES))
    baseline = _probabilities(np.tile(np.log(counts), (len(labels["test"]), 1)), rows["test"]["free_hits"], 1.0)
    baseline_loss = _metrics(baseline, labels["test"])["log_loss"]
    assert abs(baseline_loss - incumbent["metrics"]["test"]["frequency_baseline_log_loss"]) < 1e-10
    incumbent_logits = np.asarray(incumbent["coef"], dtype=float) @ encoder.transform(rows["test"]["X"]).T.toarray() + np.asarray(incumbent["intercept"], dtype=float)[:, None]
    incumbent_probs = _probabilities(incumbent_logits.T, rows["test"]["free_hits"], float(incumbent["temperature"]))
    recomputed_incumbent = _metrics(incumbent_probs, labels["test"])
    for metric, value in recomputed_incumbent.items():
        assert abs(value - incumbent["metrics"]["test"][metric]) < 1e-10, (metric, value)
    candidate_rows = []
    for c_value in (0.001, 0.01, 0.1):
        model = LogisticRegression(C=c_value, max_iter=2000, solver="lbfgs").fit(train_x, labels["train"])
        if int(model.n_iter_.max()) >= 2000:
            raise RuntimeError("Candidate did not converge")
        cal_logits = model.decision_function(encoder.transform(rows["calibration"]["X"]))
        test_logits = model.decision_function(encoder.transform(rows["test"]["X"]))
        temperature = fit_temperature(cal_logits, labels["calibration"], rows["calibration"]["free_hits"])
        probs = _probabilities(test_logits, rows["test"]["free_hits"], temperature)
        metrics = _metrics(probs, labels["test"])
        metrics.update({
            "regularization_c": c_value, "temperature": temperature,
            "frequency_baseline_log_loss": baseline_loss,
            "fit_iterations": int(model.n_iter_.max()),
            "match_cluster_uncertainty": match_bootstrap_log_loss(probs, labels["test"], rows["test"]["matches"], baseline, seed=42, repetitions=2000),
            "incumbent_comparison": match_bootstrap_log_loss(probs, labels["test"], rows["test"]["matches"], incumbent_probs, seed=42, repetitions=2000),
        })
        candidate_rows.append(metrics)
        print(json.dumps({"candidate": c_value, "metrics": metrics}, allow_nan=False), flush=True)
    result = {
        "schema_version": 1, "experiment": "bbl_regularization_20261213_v4",
        "protocol": {"seed": 42, "repetitions": 2000, "only_changed_parameter": "regularization_c", "frozen_archive": True, "promotion": False},
        "incumbent": {"metrics": incumbent["metrics"], "recomputed_test_metrics": recomputed_incumbent, "archive_sha256": incumbent["archive_sha256"], "artifact_sha256": sha256(INCUMBENT)},
        "candidates": candidate_rows,
        "train_counts": incumbent["counts"], "match_counts": incumbent["match_counts"],
        "elapsed_seconds": time.monotonic() - start,
    }
    with open(os.path.join(OUTPUT, "results.json"), "w", encoding="utf-8") as handle:
        json.dump(result, handle, indent=2, allow_nan=False)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
