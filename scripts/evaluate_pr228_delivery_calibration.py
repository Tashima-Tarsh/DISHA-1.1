"""Paired evaluation of PR228 legal-moment delivery calibration.

Uses pre-2025 phase targets, frozen 2026 test IDs and the original simulator
seeds. The raw arm must reproduce the stored incumbent trajectories before the
calibrated arm is accepted. No contest-rank or ownership claims are made.
"""
import collections
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import zipfile

import numpy as np

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.complete_events import empty_player
from gl_engine.intelligence.full_match_calibration import (
    RateCalibratedDeliveryModel,
    estimate_phase_targets,
)
from gl_engine.official_scoring import score_official
from scripts.run_t20_chronological_calibration_v1 import Priors, doc, roster, stable

ROOT = Path(os.environ["DISHA_T20_COHORT_DIR"])
OUT = Path(os.environ["DISHA_CALIBRATION_EVAL_OUTPUT"])
FROZEN = Path(os.environ["DISHA_FROZEN_ROWS"])
TRAIN = "2025-01-01"
N = 40
ALPHA = 100


def sha(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1048576), b""):
            digest.update(chunk)
    return digest.hexdigest()


class IncumbentAdapter:
    """Expose the existing frequency model through the delivery-model contract."""

    def __init__(self, prior):
        self.prior = prior
        self.match_format = "T20"
        self.artifact = {}
        self.index = {}

    def __call__(self, *, phase, free_hit=False, **context):
        return self.prior.frequency.predict(
            phase, free_hit, context["batter_id"], context["bowler_id"], ALPHA
        )


def training_ids(z, gender):
    ids = []
    for name in z.namelist():
        mid = Path(name).stem
        if not mid.isdigit() or not name.endswith(".json"):
            continue
        d = json.loads(z.read(name))
        info = d["info"]
        day = max(info["dates"])
        created = d.get("meta", {}).get("created")
        if (
            day < TRAIN
            and isinstance(created, str)
            and max(day, created) < TRAIN
            and info.get("match_type") in ("T20", "IT20")
            and info.get("gender") == gender
            and info.get("overs") == 20
            and info.get("balls_per_over") == 6
            and not info.get("outcome", {}).get("method")
        ):
            ids.append(mid)
    return ids


def empirical_training_outcomes(z, ids):
    totals = [[], []]
    wickets = [[], []]
    winners = collections.Counter()
    for mid in ids:
        d = json.loads(z.read(str(mid) + ".json"))
        innings = [i for i in d.get("innings", []) if not i.get("super_over")]
        if len(innings) != 2:
            continue
        scores = []
        for index, innings_row in enumerate(innings[:2]):
            runs = sum(ball["runs"]["total"] for over in innings_row["overs"] for ball in over["deliveries"])
            wkts = sum(len(ball.get("wickets", [])) for over in innings_row["overs"] for ball in over["deliveries"])
            totals[index].append(runs)
            wickets[index].append(wkts)
            scores.append(runs)
        winners["B" if scores[1] > scores[0] else "A" if scores[0] > scores[1] else "TIE"] += 1
    return {
        "team_totals": {
            "mean": [float(np.mean(totals[0])), float(np.mean(totals[1]))],
            "q10": [float(np.quantile(totals[0], 0.1)), float(np.quantile(totals[1], 0.1))],
            "q90": [float(np.quantile(totals[0], 0.9)), float(np.quantile(totals[1], 0.9))],
        },
        "wickets": {
            "mean": [float(np.mean(wickets[0])), float(np.mean(wickets[1]))],
            "q10": [float(np.quantile(wickets[0], 0.1)), float(np.quantile(wickets[1], 0.1))],
            "q90": [float(np.quantile(wickets[0], 0.9)), float(np.quantile(wickets[1], 0.9))],
        },
        "winner_probabilities": {
            key: (winners[key] + 1) / (sum(winners.values()) + 3) for key in ("A", "B", "TIE")
        },
        "training_matches": len(ids),
    }


def simulate(d, mid, prior, prepared, delivery_model):
    xa, xb, aa, ab, ka, kb, oa, ob, a, b, roles, actual_points, observed, first = prepared
    seed = stable(mid)
    simulator = BallByBallGenerativeSimulator(
        seed=seed,
        delivery_model=delivery_model,
        match_format="T20",
        venue=d["info"].get("venue"),
        dismissal_model=prior,
        fielding_model=prior.fielding(np.random.default_rng(seed + 1)),
        wicketkeeper=ka,
    )
    audited = [0]

    def audit(result):
        if not all(row.get("ledger_verified") for row in result["innings"]):
            raise RuntimeError("ledger failed")
        audited[0] += 1

    result = simulator.simulate_match_samples(
        xa,
        xb,
        n_sims=N,
        bowling_attack_a=aa,
        bowling_attack_b=ab,
        opportunities={"A": oa, "B": ob},
        wicketkeeper_b=kb,
        fielding_xi_a=a,
        fielding_xi_b=b,
        ledger_sink=audit,
    )
    if audited[0] != N:
        raise RuntimeError("missing ledger audit")
    players = np.asarray(result["samples"], dtype=float)
    totals = np.stack([result["team_totals"][key] for key in ("A", "B")], axis=1)
    wkts = np.stack([result["wickets"][key] for key in ("A", "B")], axis=1)
    if players.shape != (N, 22) or totals.shape != (N, 2) or wkts.shape != (N, 2):
        raise RuntimeError("invalid trajectory shape")
    if not np.isfinite(players).all() or not np.isfinite(totals).all() or not np.isfinite(wkts).all():
        raise RuntimeError("non-finite trajectory")
    return {
        "player_ids": result["player_ids"],
        "roles": [roles[pid] for pid in result["player_ids"]],
        "team_totals": totals.tolist(),
        "wickets": wkts.tolist(),
        "players": players.tolist(),
        "actual_team_totals": [row["runs"] for row in observed["innings"]],
        "actual_wickets": [row["wickets"] for row in observed["innings"]],
        "actual_players": [actual_points[pid] for pid in result["player_ids"]],
        "actual_fielding_points": [fielding_points(observed["players"].get(pid, empty_player())) for pid in result["player_ids"]],
        "winner": 0 if d["info"]["outcome"]["winner"] == first else 1,
        "seed": seed,
        "audited": audited[0],
    }


def fielding_points(stats):
    overs = stats["legal_balls"] // 6 + (stats["legal_balls"] % 6) / 10
    return score_official(
        match_format="T20",
        runs=stats["runs"],
        fours=stats["fours"],
        sixes=stats["sixes"],
        balls_faced=stats["balls"],
        wickets=stats["wickets"],
        bowled_lbw=stats["bowled_lbw"],
        overs_bowled=overs,
        runs_conceded=stats["conceded"],
        maidens=stats["maidens"],
        dots=stats["dots"],
        catches=stats["catches"],
        stumpings=stats["stumpings"],
        run_outs_direct=stats["run_outs_direct"],
        run_outs_indirect=stats["run_outs_indirect"],
        was_dismissed=stats["out"],
        is_playing=True,
        role="BAT",
    )["breakdown"]["fielding"]


def distribution_metrics(samples, actual):
    x = np.asarray(samples, dtype=float)
    y = np.asarray(actual, dtype=float)
    mean = x.mean(axis=0)
    lo = np.quantile(x, 0.1, axis=0)
    hi = np.quantile(x, 0.9, axis=0)
    error = mean - y
    return {
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(np.square(error).mean())),
        "bias": float(error.mean()),
        "coverage90": float(((y >= lo) & (y <= hi)).mean()),
        "interval_width": float((hi - lo).mean()),
        "interval_score": float((hi - lo + 10 * np.maximum(lo - y, 0) + 10 * np.maximum(y - hi, 0)).mean()),
    }


def aggregate(rows, key, variant=None):
    actual_key = "actual_" + key
    errors = []
    coverage = []
    widths = []
    scores = []
    for row in rows:
        source = row if variant is None else row[variant]
        x = np.asarray(source[key], dtype=float)
        y = np.asarray(row[actual_key], dtype=float)
        mean = x.mean(axis=0)
        lo = np.quantile(x, 0.1, axis=0)
        hi = np.quantile(x, 0.9, axis=0)
        errors.extend((mean - y).tolist())
        coverage.extend(((y >= lo) & (y <= hi)).tolist())
        widths.extend((hi - lo).tolist())
        scores.extend((hi - lo + 10 * np.maximum(lo - y, 0) + 10 * np.maximum(y - hi, 0)).tolist())
    error = np.asarray(errors)
    return {
        "mae": float(np.abs(error).mean()),
        "rmse": float(np.sqrt(np.square(error).mean())),
        "bias": float(error.mean()),
        "coverage90": float(np.mean(coverage)),
        "interval_width": float(np.mean(widths)),
        "interval_score": float(np.mean(scores)),
    }


def winner_metrics(rows, variant):
    losses = []
    briers = []
    for row in rows:
        totals = np.asarray(row[variant]["team_totals"], dtype=float)
        counts = np.asarray(
            [(totals[:, 0] > totals[:, 1]).sum(), (totals[:, 0] < totals[:, 1]).sum(), (totals[:, 0] == totals[:, 1]).sum()],
            dtype=float,
        )
        p = (counts + 1) / (len(totals) + 3)
        actual = np.eye(3)[row[variant]["winner"]]
        losses.append(-math.log(max(p[row[variant]["winner"]], 1e-15)))
        briers.append(np.square(p - actual).sum())
    return {"log_loss": float(np.mean(losses)), "brier": float(np.mean(briers))}


def empirical_metrics(rows, baseline):
    winners = baseline["winner_probabilities"]
    losses = []
    briers = []
    total_errors = []
    wicket_errors = []
    for row in rows:
        total_errors.extend((np.asarray(baseline["team_totals"]["mean"]) - row["actual_team_totals"]).tolist())
        wicket_errors.extend((np.asarray(baseline["wickets"]["mean"]) - row["actual_wickets"]).tolist())
        actual = np.eye(3)[row["winner"]]
        p = np.asarray([winners["A"], winners["B"], winners["TIE"]])
        losses.append(-math.log(max(p[row["winner"]], 1e-15)))
        briers.append(np.square(p - actual).sum())

    def point_metrics(errors):
        values = np.asarray(errors)
        return {
            "mae": float(np.abs(values).mean()),
            "rmse": float(np.sqrt(np.square(values).mean())),
            "bias": float(values.mean()),
        }

    return {
        "team_totals": point_metrics(total_errors),
        "wickets": point_metrics(wicket_errors),
        "winner": {"log_loss": float(np.mean(losses)), "brier": float(np.mean(briers))},
    }


def paired_delta_ci(rows, key, metric, seed=20261221):
    deltas = []
    for row in rows:
        raw = distribution_metrics(row["raw"][key], row["actual_" + key])[metric]
        calibrated = distribution_metrics(row["calibrated"][key], row["actual_" + key])[metric]
        deltas.append(calibrated - raw)
    rng = np.random.default_rng(seed)
    values = np.asarray(deltas)
    boot = values[rng.integers(0, len(values), (2000, len(values)))].mean(axis=1)
    return {
        "mean_delta": float(values.mean()),
        "ci95": np.quantile(boot, [0.025, 0.975]).tolist(),
        "scope": "calibrated minus raw; negative favors calibration",
    }


def run(gender):
    OUT.mkdir(parents=True, exist_ok=True)
    source = ROOT / f"all-t20-{gender}.zip"
    frozen = [json.loads(line) for line in FROZEN.read_text().splitlines() if line.strip()]
    test_rows = [row for row in frozen if row["split"] == "test"]
    limit = int(os.environ.get("DISHA_EVAL_LIMIT", "0"))
    if limit:
        test_rows = test_rows[:limit]
    with zipfile.ZipFile(source) as z:
        ids = training_ids(z, gender)
        prior = Priors(z, {"training_ids": ids, "cutoff": TRAIN}, "T20")
        phase_targets = estimate_phase_targets((doc(z, mid) for mid in ids), match_format="T20")
        baseline = empirical_training_outcomes(z, ids)
        incumbent = IncumbentAdapter(prior)
        calibrated_model = RateCalibratedDeliveryModel(incumbent, phase_targets)
        output_rows = []
        max_reproduction_error = 0.0
        for index, frozen_row in enumerate(test_rows, 1):
            mid = frozen_row["match_id"]
            d = doc(z, mid)
            prepared = roster(d, prior)
            raw = simulate(d, mid, prior, prepared, incumbent)
            calibrated = simulate(d, mid, prior, prepared, calibrated_model)
            if raw["player_ids"] != frozen_row["player_ids"]:
                raise ValueError("player order differs from frozen protocol: " + mid)
            for key in ("team_totals", "wickets", "players"):
                difference = float(
                    np.max(np.abs(np.asarray(raw[key]) - np.asarray(frozen_row[key])))
                )
                max_reproduction_error = max(max_reproduction_error, difference)
            row = {
                "match_id": mid,
                "date": frozen_row["date"],
                "league": frozen_row["league"],
                "actual_team_totals": raw["actual_team_totals"],
                "actual_wickets": raw["actual_wickets"],
                "actual_players": raw["actual_players"],
                "actual_fielding_points": raw["actual_fielding_points"],
                "winner": raw["winner"],
                "seed": raw["seed"],
                "raw": raw,
                "calibrated": calibrated,
            }
            output_rows.append(row)
            print(gender, index, "/", len(test_rows), mid, "completed", flush=True)
    if max_reproduction_error != 0.0:
        raise RuntimeError("Raw arm did not exactly reproduce frozen trajectories: " + str(max_reproduction_error))
    report = {
        "schema": "disha.t20.delivery-calibration-paired-evaluation.v1",
        "scope": "Pre-2025 phase targets; frozen 2026 test IDs and seeds; paired raw versus legal-moment calibration; no model selection on test.",
        "gender": gender,
        "source_archive_sha256": sha(source),
        "frozen_rows_sha256": sha(FROZEN),
        "training_matches": len(ids),
        "test_matches": len(output_rows),
        "trajectories_per_arm": len(output_rows) * N,
        "phase_targets": phase_targets,
        "raw_reproduction_max_abs_error": max_reproduction_error,
        "empirical_baseline": baseline,
        "metrics": {
            "raw": {
                "team_totals": aggregate(output_rows, "team_totals", "raw"),
                "wickets": aggregate(output_rows, "wickets", "raw"),
                "players": aggregate(output_rows, "players", "raw"),
                "winner": winner_metrics(output_rows, "raw"),
            },
            "calibrated": {
                "team_totals": aggregate(output_rows, "team_totals", "calibrated"),
                "wickets": aggregate(output_rows, "wickets", "calibrated"),
                "players": aggregate(output_rows, "players", "calibrated"),
                "winner": winner_metrics(output_rows, "calibrated"),
            },
            "empirical": empirical_metrics(output_rows, baseline),
        },
        "paired_deltas": {
            key: {
                metric: paired_delta_ci(output_rows, key, metric)
                for metric in ("mae", "rmse", "bias", "coverage90", "interval_score")
            }
            for key in ("team_totals", "wickets", "players")
        },
        "limitations": [
            "Retrospective source XI/toss; not independently timestamped pre-match evidence.",
            "Player points use current reconstructed scoring and prior-inferred roles, not platform actual points.",
            "No joint/correlation recalibration is applied; winner probabilities derive from simulated team totals.",
            "No actual contest identity, ownership, leaderboard or rank calibration.",
            "Fielding actuals are retained, but simulator samples expose total points only, so fielding-specific simulation MAE is not claimed.",
        ],
    }
    (OUT / f"{gender}-paired-rows.json").write_text(json.dumps(output_rows, separators=(",", ":")))
    (OUT / f"{gender}-report.json").write_text(json.dumps(report, indent=2, allow_nan=False))
    print("REPORT", gender, json.dumps(report["metrics"], separators=(",", ":")), flush=True)


if __name__ == "__main__":
    run(sys.argv[1])
