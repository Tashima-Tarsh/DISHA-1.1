"""Delivery-level matchup/phase evaluation for PR228 legal-moment calibration."""
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import zipfile

import numpy as np

from gl_engine.intelligence.delivery import OUTCOMES, classify, format_phase
from gl_engine.intelligence.full_match_calibration import (
    RateCalibratedDeliveryModel,
    estimate_phase_targets,
)
from scripts.evaluate_pr228_delivery_calibration import (
    IncumbentAdapter,
    doc,
    training_ids,
)
from scripts.run_t20_chronological_calibration_v1 import Priors

ROOT = Path(os.environ["DISHA_T20_COHORT_DIR"])
OUT = Path(os.environ["DISHA_CALIBRATION_EVAL_OUTPUT"])
FROZEN = Path(os.environ["DISHA_FROZEN_ROWS"])


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class PhaseOnly:
    def __init__(self, prior):
        self.prior = prior
        self.match_format = "T20"
        self.artifact = {}
        self.index = {}

    def __call__(self, *, phase, free_hit=False, **context):
        return self.prior.frequency.predict(
            phase, free_hit, context["batter_id"], context["bowler_id"], None
        )


def add_metrics(group, outcome, predictions):
    group["n"] += 1
    target = np.eye(len(OUTCOMES))[outcome]
    for name, probabilities in predictions.items():
        p = np.clip(np.asarray(probabilities, dtype=float), 1e-15, 1)
        p /= p.sum()
        group[name + "_log_loss"] += -math.log(p[outcome])
        group[name + "_brier"] += float(np.square(p - target).sum())


def finalize(groups):
    result = {}
    for name, group in groups.items():
        n = group["n"]
        result[name] = {
            "deliveries": n,
            **{key: value / n for key, value in group.items() if key != "n"},
        }
    return result


def run(gender):
    source = ROOT / f"all-t20-{gender}.zip"
    frozen = [json.loads(line) for line in FROZEN.read_text().splitlines() if line.strip()]
    test_rows = [row for row in frozen if row["split"] == "test"]
    with zipfile.ZipFile(source) as z:
        ids = training_ids(z, gender)
        prior = Priors(z, {"training_ids": ids, "cutoff": "2025-01-01"}, "T20")
        phase_targets = estimate_phase_targets(
            (doc(z, mid) for mid in ids), match_format="T20"
        )
        incumbent = IncumbentAdapter(prior)
        calibrated = RateCalibratedDeliveryModel(incumbent, phase_targets)
        empirical = PhaseOnly(prior)
        groups = collections.defaultdict(collections.Counter)
        for index, frozen_row in enumerate(test_rows, 1):
            d = doc(z, frozen_row["match_id"])
            people = d["info"]["registry"]["people"]
            venue = d["info"].get("venue", "UNKNOWN")
            for innings_number, innings in enumerate(d.get("innings", []), 1):
                if innings.get("super_over"):
                    continue
                free_hit = False
                for over in innings["overs"]:
                    phase = format_phase(over["over"], "T20")
                    for ball in over["deliveries"]:
                        outcome = classify(ball)
                        extras = ball.get("extras", {})
                        if outcome is not None and not (free_hit and outcome == "WICKET"):
                            batter = people[ball["batter"]]
                            bowler = people[ball["bowler"]]
                            context = {"batter_id": batter, "bowler_id": bowler,
                                       "innings": innings_number, "venue": venue}
                            predictions = {
                                "empirical": empirical(phase=phase, free_hit=free_hit, **context),
                                "raw": incumbent(phase=phase, free_hit=free_hit, **context),
                                "calibrated": calibrated(phase=phase, free_hit=free_hit, **context),
                            }
                            y = OUTCOMES.index(outcome)
                            for group in ("all", "phase:" + phase,
                                          "innings:" + str(innings_number),
                                          "league:" + frozen_row["league"],
                                          "venue:" + venue):
                                add_metrics(groups[group], y, predictions)
                        free_hit = "noballs" in extras or (free_hit and "wides" in extras)
            print(gender, index, "/", len(test_rows), frozen_row["match_id"], flush=True)
    report = {
        "schema": "disha.t20.delivery-calibration-metrics.v1",
        "scope": "Batter/bowler-conditioned incumbent, phase-only empirical baseline, and PR228 calibrated wrapper on frozen 2026 test deliveries.",
        "gender": gender,
        "source_archive_sha256": sha(source),
        "frozen_rows_sha256": sha(FROZEN),
        "training_matches": len(ids),
        "test_matches": len(test_rows),
        "phase_targets": phase_targets,
        "overall": finalize({"all": groups["all"]})["all"],
        "by_phase": finalize({k: v for k, v in groups.items() if k.startswith("phase:")}),
        "by_innings": finalize({k: v for k, v in groups.items() if k.startswith("innings:")}),
        "by_league": finalize({k: v for k, v in groups.items() if k.startswith("league:")}),
        "by_venue": finalize({k: v for k, v in groups.items() if k.startswith("venue:")}),
        "promotion": False,
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{gender}-delivery-metrics.json").write_text(
        json.dumps(report, indent=2, allow_nan=False) + "\n"
    )
    print("DELIVERY_REPORT", gender, json.dumps(report["overall"], separators=(",", ":")), flush=True)


if __name__ == "__main__":
    run(sys.argv[1])
