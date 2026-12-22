"""Aeon sequential-pattern model using each player's last ten matches."""
import hashlib
import json
import os
from pathlib import Path

import numpy as np

from common import CANDIDATE, cohort_rows, incumbent_predictions, metric, point_targets, provenance, save


def temporal_tensor(frame, target, *, length=10):
    """Return per-row past-only sequence tensors, padded only with zero-counts.

    The target row never contributes to its own feature history. Match dates
    are strictly increasing within a player's rows.
    """
    rows = frame[["player_id", "date", "match_id", target]].copy()
    tensors = np.zeros((len(rows), 1, length), dtype=float)
    for pid, positions in frame.groupby("player_id", sort=False).indices.items():
        order = np.asarray(positions)
        assert len(order) == len(set(order))
        values = frame.loc[order, target].to_numpy(dtype=float)
        dates = frame.loc[order, "date"].to_numpy(dtype=str)
        for i, row_index in enumerate(order):
            prior = np.flatnonzero(dates[:i] < dates[i])
            history = values[prior][-length:]
            if len(history):
                tensors[row_index, 0, -len(history):] = history
    return tensors


def main():
    candidate = json.load(open(CANDIDATE))
    for cohort in ("male_T20", "female_T20"):
        frame, masks = cohort_rows(cohort)
        frame = frame.sort_values(["player_id", "date", "match_id"]).reset_index(drop=True)
        # Frame order already provides one row per match per player; if there
        # are multiple matches on one date, their history is frozen at the day
        # level as in the original training protocol.
        X = temporal_tensor(frame, "actual_points_if_nonbowler")
        y = frame.actual_points_if_nonbowler.to_numpy(dtype=float)
        ref = incumbent_predictions(candidate, cohort, frame, masks["test"])
        incumbent = ref["candidate"][:, 5]
        prior = frame.loc[masks["test"], "recent10_points_if_nonbowler"].to_numpy(dtype=float)
        y_test = y[masks["test"]]
        from aeon.regression.convolution_based import MiniRocketRegressor
        rocket = MiniRocketRegressor(n_kernels=1000, random_state=42, n_jobs=1)
        rocket.fit(X[masks["train"]], y[masks["train"]])
        prediction = np.maximum(rocket.predict(X[masks["test"]]), 0)
        np.savez_compressed(
            os.path.join(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results"), f"{cohort}-aeon-predictions.npz"),
            actual=y_test, candidate=prediction, incumbent=incumbent,
            match_id=frame.loc[masks["test"], "match_id"].to_numpy(),
        )
        test_ids = frame.loc[masks["test"], "match_id"].to_numpy()
        delta = []
        for mid in np.unique(test_ids):
            ix = test_ids == mid
            delta.append(np.abs(prediction[ix] - y_test[ix]).mean() - np.abs(incumbent[ix] - y_test[ix]).mean())
        delta = np.asarray(delta)
        rng = np.random.default_rng(20261221)
        ci = np.quantile(delta[rng.integers(0, len(delta), (2000, len(delta)))].mean(axis=1), [.025, .975])
        report = {
            "schema": "disha.top10.aeon-evaluation.v2",
            "cohort": cohort,
            "status": "IMPROVES_V2_NONBOWLER" if metric(y_test, prediction)["mae"] < metric(y_test, incumbent)["mae"] else "NO_IMPROVEMENT",
            "provenance": provenance(),
            "algorithm": "MiniRocketRegressor; 1000 kernels; seed 42; one-channel length-10 past-match sequence per player",
            "target": "actual_points_if_nonbowler",
            "sequence_length": 10,
            "zero_padding": "Only missing prior matches; no future values",
            "train_rows": int(masks["train"].sum()), "test_rows": int(masks["test"].sum()),
            "baseline": metric(y_test, prior),
            "incumbent_candidate": metric(y_test, incumbent),
            "candidate": metric(y_test, prediction),
            "delta_vs_incumbent": {"mean_mae": float(delta.mean()), "ci95": ci.tolist()},
            "scope": "Past-match point sequence; not a full ball-by-ball model or contest-rank calibration",
            "active_production_binding": False,
        }
        save(cohort + "-aeon", report)


if __name__ == "__main__":
    main()
