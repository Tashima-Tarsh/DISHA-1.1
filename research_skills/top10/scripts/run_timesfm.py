"""TimesFM 2.5 zero-shot forecasting on real past-only player point histories."""
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import timesfm

from common import CANDIDATE, cohort_rows, incumbent_predictions, metric, point_targets, provenance, save
from run_aeon import temporal_tensor

REVISION = "1d952420fba87f3c6dee4f240de0f1a0fbc790e3"


def main():
    candidate = json.load(open(CANDIDATE))
    model = timesfm.TimesFM_2p5_200M_torch.from_pretrained(
        os.environ.get("DISHA_TIMESFM_CHECKPOINT", "/opt/disha-training/timesfm-2.5-200m"), torch_compile=False, local_files_only=True
    )
    model.compile(timesfm.ForecastConfig(
        max_context=512, max_horizon=1, per_core_batch_size=1,
        normalize_inputs=True, use_continuous_quantile_head=True,
        force_flip_invariance=True, infer_is_positive=False,
        fix_quantile_crossing=True,
    ))
    for cohort in ("male_T20", "female_T20"):
        frame, masks = cohort_rows(cohort)
        frame = frame.sort_values(["player_id", "date", "match_id"]).reset_index(drop=True)
        X = temporal_tensor(frame, "actual_points_if_nonbowler")[:, 0, :]
        y = frame.actual_points_if_nonbowler.to_numpy(dtype=float)
        test_indices = np.flatnonzero(masks["test"])
        # Select by actual calendar date, not the tail of player ordering.
        ordered = frame.loc[test_indices, ["date", "match_id", "player_id"]].copy()
        ordered["index"] = test_indices
        ordered = ordered.sort_values(["date", "match_id", "player_id", "index"], kind="stable")
        origins = ordered["index"].to_numpy()[-min(128, len(ordered)):]
        ref = incumbent_predictions(candidate, cohort, frame, origins)
        inputs = [X[index].astype(np.float32) for index in origins]
        started = time.monotonic()
        point, quantiles = model.forecast(horizon=1, inputs=inputs)
        elapsed = time.monotonic() - started
        point = point[:, 0]
        lower = quantiles[:, 0, 1]
        upper = quantiles[:, 0, 9]
        actual = y[origins]
        incumbent = ref["candidate"][:, 5]
        prior = frame.recent10_points_if_nonbowler.to_numpy(dtype=float)[origins]
        assert point.shape == actual.shape
        assert np.isfinite(quantiles).all()
        assert np.all(np.diff(quantiles[..., 1:], axis=-1) >= 0)
        ids = frame.loc[origins, "match_id"].to_numpy()
        delta = []
        for mid in np.unique(ids):
            ix = ids == mid
            delta.append(np.abs(point[ix] - actual[ix]).mean() - np.abs(incumbent[ix] - actual[ix]).mean())
        delta = np.asarray(delta)
        rng = np.random.default_rng(20261221)
        ci = np.quantile(delta[rng.integers(0, len(delta), (2000, len(delta)))].mean(axis=1), [.025, .975])
        candidate_metrics = metric(actual, point)
        candidate_metrics["nominal80_interval_coverage"] = float(((actual >= lower) & (actual <= upper)).mean())
        candidate_metrics["nominal80_interval_width"] = float((upper - lower).mean())
        output = Path(os.environ.get("DISHA_TOP10_RESULTS", "/opt/disha-training/top10-results")) / f"{cohort}-timesfm-predictions.npz"
        np.savez_compressed(output, origins=origins, actual=actual, point=point,
                            lower=lower, upper=upper, incumbent=incumbent, prior=prior)
        report = {
            "schema": "disha.top10.timesfm-evaluation.v1",
            "cohort": cohort,
            "status": "IMPROVES_V2_NONBOWLER" if candidate_metrics["mae"] < metric(actual, incumbent)["mae"] else "NO_IMPROVEMENT",
            "provenance": provenance(),
            "model_id": "google/timesfm-2.5-200m-pytorch",
            "revision": REVISION,
            "checkpoint_sha256": hashlib.sha256((Path(os.environ.get("DISHA_TIMESFM_CHECKPOINT", "/opt/disha-training/timesfm-2.5-200m")) / "model.safetensors").read_bytes()).hexdigest(),
            "target": "actual_points_if_nonbowler",
            "context": "Last ten actual non-bowler points per player; no future values; padded only for missing history",
            "forecast_horizon": 1,
            "origins": len(origins),
            "unique_matches": int(frame.loc[origins, "match_id"].nunique()),
            "date_range": [str(frame.loc[origins, "date"].min()), str(frame.loc[origins, "date"].max())],
            "forecast_origin_scope": "Most recent 128 2026 test rows per cohort, predeclared bounded evaluation; not full-holdout qualification",
            "elapsed_seconds": elapsed,
            "baseline": metric(actual, prior),
            "incumbent_candidate": metric(actual, incumbent),
            "candidate": candidate_metrics,
            "delta_vs_incumbent": {"mean_mae": float(delta.mean()), "ci95": ci.tolist()},
            "prediction_artifact_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
            "interval_scope": "Model quantiles are nominal until separately calibrated on relevant cricket history",
            "active_production_binding": False,
        }
        save(cohort + "-timesfm", report)


if __name__ == "__main__":
    main()
