import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from gl_engine.intelligence.player_dispersion import apply, coverage, fit, load


def test_underdispersed_samples_are_widened_without_mean_change():
    rng = np.random.default_rng(42)
    train_samples = [rng.normal(0, 1, (200, 4)) for _ in range(6)]
    train_observed = [rng.normal(0, 3, 4) for _ in range(6)]
    artifact = fit(train_samples, [["a", "b", "c", "d"] for _ in range(6)], train_observed)
    test_samples = rng.normal(0, 1, (300, 4))
    test_observed = rng.normal(0, 3, 4)
    fitted = apply(test_samples, ["a", "b", "c", "d"], artifact)
    raw = coverage([(v["raw_p10"], v["raw_p90"]) for v in fitted.values()], test_observed)
    calibrated = coverage([(v["calibrated_p10"], v["calibrated_p90"]) for v in fitted.values()], test_observed)
    assert raw < calibrated
    assert 0.65 <= calibrated <= 0.95
    for i, pid in enumerate(["a", "b", "c", "d"]):
        assert np.isclose(fitted[pid]["mean"], np.mean(test_samples[:, i]))
        assert fitted[pid]["calibrated_p10"] <= fitted[pid]["calibrated_p90"]
    assert artifact["mean_forecast_unchanged"] is True
    assert artifact["joint_samples_reconstructed"] is False


def test_scale_does_not_double_count_bias_and_additive_loads(tmp_path):
    samples = [np.zeros((5, 1)) for _ in range(3)]
    observed = [np.array([10.0]) for _ in range(3)]
    ids = [["a"] for _ in range(3)]
    scale = fit(samples, ids, observed, method="scale")
    assert apply(np.zeros((5, 1)), ["a"], scale)["a"]["calibrated_p10"] == 10.0
    additive = fit(samples, ids, observed, method="additive")
    additive.update({
        "source_report_sha256": "a" * 64,         "training_match_ids": ["m1", "m2", "m3"],
        "test_match_ids": ["m4"], "training_dates": ["2024-01-01", "2024-01-02", "2024-01-03"],
        "test_dates": ["2024-01-04"], "training_cutoff": "2024-01-03",
        "cutoff": "2024-01-04", "competition": "BBL", "gender": "male", "format": "T20",
        "candidate_methods_evaluated": ["scale", "additive"],
        "method_selection_performed": True, "confirmation_cohort_used": False,
        "independent_confirmation": False, "predictive_validation": False,
    })
    path = tmp_path / "artifact.json"
    path.write_text(json.dumps(additive))
    loaded = load(path, expected_sha256=__import__("hashlib").sha256(path.read_bytes()).hexdigest(),
                  expected_source_report_sha256="a" * 64, fixture_date="2024-02-01")
    assert loaded["sha256"]
    with pytest.raises(ValueError, match="predate fixture"):
        load(path, expected_sha256=__import__("hashlib").sha256(path.read_bytes()).hexdigest(),
             expected_source_report_sha256="a" * 64, fixture_date="2024-01-03")
    with pytest.raises(ValueError, match="source report mismatch"):
        load(path, expected_sha256=__import__("hashlib").sha256(path.read_bytes()).hexdigest(),
             expected_source_report_sha256="b" * 64, fixture_date="2024-02-01")


def test_evaluator_binds_split_and_never_silently_overwrites(tmp_path):
    rng = np.random.default_rng(7)
    rows = []
    for i in range(6):
        ids = list("abcd")
        rows.append({"match_id": f"m{i}", "date": f"2024-01-0{i + 1}",
                     "metrics": {"candidate": {"joint_samples": rng.normal(0, 1, (20, 4)).tolist(),
                                                "player_ids": ids,
                                                "observed_points": rng.normal(0, 2, 4).tolist()}}})
    source = tmp_path / "source.json"
    source.write_text(json.dumps({"rows": rows, "competition": "BBL", "gender": "male", "format": "T20"}))
    output = tmp_path / "output"
    root = Path(__file__).resolve().parents[1]
    command = [sys.executable, str(root / "scripts/evaluate_player_dispersion.py"),
               "--report", str(source), "--output-dir", str(output),
               "--train-matches", "3", "--variant", "candidate", "--method", "additive",
               "--selection-history", "scale,additive", "--source-revision", "unit-test",
               "--competition", "BBL", "--gender", "male", "--format", "T20"]
    env = {**os.environ, "PYTHONPATH": str(root)}
    subprocess.run(command, cwd=root, env=env, check=True, capture_output=True)
    artifact = json.loads((output / "player-dispersion-artifact.json").read_text())
    assert artifact["cutoff"] == "2024-01-06"
    assert set(artifact["training_match_ids"]).isdisjoint(artifact["test_match_ids"])
    assert artifact["candidate_methods_evaluated"] == ["scale", "additive"]
    with pytest.raises(subprocess.CalledProcessError):
        subprocess.run(command, cwd=root, env=env, check=True, capture_output=True)
    subprocess.run(command + ["--overwrite"], cwd=root, env=env, check=True, capture_output=True)
    duplicate = dict(rows[0])
    source.write_text(json.dumps({"rows": rows + [duplicate], "competition": "BBL", "gender": "male", "format": "T20"}))
    with pytest.raises(subprocess.CalledProcessError):
        subprocess.run(command + ["--overwrite"], cwd=root, env=env, check=True, capture_output=True)


def test_invalid_alignment_fails_closed():
    with pytest.raises(ValueError, match="align"):
        fit([np.zeros((10, 3))], [["a", "b"]], [[1., 2., 3.]])
    with pytest.raises(ValueError, match="At least two"):
        fit([], [], [])
