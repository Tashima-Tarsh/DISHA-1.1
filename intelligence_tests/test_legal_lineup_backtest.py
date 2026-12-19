import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

from gl_engine.intelligence.legal_lineup_backtest import evaluate
from scripts.prepare_ilt20_legal_backtest import official_participants
from scripts.prepare_ilt20_empirical_predictions import build as build_empirical, availability


def document():
    roles = ["WK", "BAT", "AR", "BOWL"]
    pool = [{"id": str(i), "side": "A" if i < 11 else "B", "role": roles[i % 4],
             "credits": 8.0, "source": "test historical evidence"} for i in range(22)]
    rng = np.random.default_rng(42)
    means = 1000 + 3 * np.arange(22)
    predictions = {str(i): {"mean": float(means[i]), "p10": float(means[i] - 8),
                            "p50": float(means[i]), "p90": float(means[i] + 10)} for i in range(22)}
    actual = {str(i): float(50 + rng.normal(0, 15)) for i in range(22)}
    return {
        "schema_version": "disha.legal-lineup-backtest.input.v1",
        "matches": [{
            "match_id": "unit-match", "match_start_utc": "2026-12-08T14:30:00Z",
            "prediction_frozen_at": "2026-12-08T14:00:00Z",
            "prediction_source": "unit test frozen predictions",
            "actual_points_source": "unit test reconstructed points",
            "scoring_rule_version": "unit-test-v1",
            "contest_rules_verified": True, "pre_match_pool_verified": False,
            "platform_points_verified": False,
            "pool": pool,
            "rules": {"credit_budget": 100, "max_per_side": 7,
                      "role_limits": {role: [1, 6] for role in roles},
                      "captain_multiplier": 2, "vice_multiplier": 1.5,
                      "source": "unit test rules"},
            "predicted_points": predictions, "actual_points": actual,
        }],
    }


def test_legal_backtest_uses_exact_lineups_and_random_legal_baseline():
    result = evaluate(document(), random_lineups=100)
    assert result["matches"] == 1
    assert result["legal_constraints_satisfied"] is True
    assert result["role_credit_constraints_verified"] is False
    assert result["actual_contest_rank_verified"] is False
    assert result["qualification_go"] is False
    assert result["platform_points_verified"] is False
    assert result["pre_match_pool_verified"] is False
    row = result["rows"][0]
    assert row["legal_lineup_count"] == 612_672
    assert row["legal_c_v_assignment_count"] == 612_672 * 110
    assert row["hindsight_legal_optimum_points"] >= row["model_points"]
    assert row["hindsight_legal_optimum_points"] >= row["mean_legal_baseline_points"]
    assert row["model_regret"] >= 0
    assert row["mean_baseline_regret"] >= 0
    assert row["random_lineup_sample_size"] == 100
    assert 0 <= row["model_percentile_vs_random_legal"] <= 1
    assert row["optimizer_proof"]["global_optimality_proven"] is True
    assert row["optimizer_proof"]["materialized_c_v_assignment_table"] is False


def test_empirical_cutoff_rejects_future_self_contamination():
    doc = document()
    with pytest.raises(ValueError, match="match date"):
        build_empirical(doc, Path("/unused"), "2026-12-09")
    doc = document()
    doc["matches"][0]["match_start_utc"] = "2026-12-10T14:30:00Z"
    with pytest.raises(ValueError, match="prediction freeze"):
        build_empirical(doc, Path("/unused"), "2026-12-09")


def test_empirical_availability_uses_top_level_metadata():
    match = {"info": {"dates": ["2026-01-01"]}, "meta": {"created": "2026-02-01"}}
    assert availability(match, "2026-01-15") == "after_created"
    match["meta"]["created"] = "2026-01-10"
    assert availability(match, "2026-01-15") is None
    match["info"]["dates"] = ["2026-01-20"]
    assert availability(match, "2026-01-15") == "after_match_date"


def test_official_participants_use_xi_and_replacement_metadata():
    doc = {"info": {"players": {"A": ["a", "b"], "B": ["c", "d"]}},
           "innings": [{"overs": [{"deliveries": [{"replacements": {"match": [
               {"in": "b", "out": "a", "team": "A", "reason": "impact_player"}
           ]}}]}]}]}
    assert official_participants(doc) == {"a": "A", "b": "A", "c": "B", "d": "B"}
    doc["innings"][0]["overs"][0]["deliveries"][0]["replacements"]["match"][0]["in"] = "missing"
    with pytest.raises(ValueError, match="Replacement player"):
        official_participants(doc)


def test_cli_writes_source_and_input_digests(tmp_path):
    source = tmp_path / "input.json"
    output = tmp_path / "report.json"
    source.write_text(json.dumps(document()))
    root = Path(__file__).resolve().parents[1]
    env = {**os.environ, "PYTHONPATH": str(root)}
    subprocess.run([sys.executable, str(root / "scripts/run_legal_lineup_backtest.py"),
                    "--input", str(source), "--output", str(output),
                    "--random-lineups", "100", "--seed", "42",
                    "--source-revision", "unit-test-revision"],
                   cwd=root, env=env, check=True, capture_output=True, text=True)
    report = json.loads(output.read_text())
    assert report["source_revision"] == "unit-test-revision"
    assert report["input_sha256"]
    assert report["rows"][0]["legal_lineup_count"] == 612_672

    doc = document()
    original = copy.deepcopy(doc)
    doc["matches"][0]["prediction_frozen_at"] = "2026-12-08T15:00:00Z"
    with pytest.raises(ValueError, match="frozen"):
        evaluate(doc, random_lineups=100)
    doc = copy.deepcopy(original)
    doc["matches"][0]["contest_rules_verified"] = False
    with pytest.raises(ValueError, match="rules"):
        evaluate(doc, random_lineups=100)
    doc = copy.deepcopy(original)
    doc["matches"][0]["actual_points"].pop("0")
    with pytest.raises(ValueError, match="align"):
        evaluate(doc, random_lineups=100)
    doc = copy.deepcopy(original)
    with pytest.raises(ValueError, match="100-100000"):
        evaluate(doc, random_lineups=10)
