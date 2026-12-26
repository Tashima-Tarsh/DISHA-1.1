"""Streaming scenario frequencies and deterministic ledger digests."""
import hashlib
import json

import pytest

from gl_engine.intelligence.scenario_reporting import ScenarioAccumulator, summarize_scenarios


def ledger(n=120, wickets=()):
    runs = 0
    out = []
    for index in range(n):
        runs += 2
        out.append({"legal_before": index, "legal_after": index + 1,
                    "runs_before": runs - 2, "runs_after": runs,
                    "wickets_before": len([x for x in wickets if x < index]),
                    "wickets_after": len([x for x in wickets if x <= index]),
                    "batter": "p1", "bowler": "b1", "outcome": "2"})
    return out


def test_scenario_accumulator_counts_every_trajectory_once_and_computes_mcse():
    accumulator = ScenarioAccumulator()
    accumulator.add(ledger(), innings="first")
    accumulator.add(ledger(wickets=(1, 2, 3)), innings="first")
    report = accumulator.to_dict()
    assert report["sample_count"] == 2
    assert len(report["scenarios"]) == 50
    assert report["registry_version"] == "v2-50"
    assert next(r for r in report["scenarios"] if r["id"] == "early_swing_cluster")["count"] == 1
    powerplay = next(row for row in report["scenarios"] if row["id"] == "powerplay_domination")
    assert powerplay["count"] == 1
    assert powerplay["frequency"] == 0.5
    assert powerplay["mcse"] == pytest.approx((0.5 * 0.5 / 2) ** 0.5)
    collapse = next(row for row in report["scenarios"] if row["id"] == "powerplay_collapse")
    assert collapse["count"] == 1
    assert collapse["mcse"] == pytest.approx((0.5 * 0.5 / 2) ** 0.5)
    assert report["probability_scope"] == "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES"


def test_scenario_digest_changes_with_ledger_and_is_reproducible():
    first = summarize_scenarios([ledger()], innings="first")
    second = summarize_scenarios([ledger()], innings="first")
    changed = summarize_scenarios([ledger(wickets=(1,))], innings="first")
    assert first["scenario_digest"] == second["scenario_digest"]
    assert first["scenario_digest"] != changed["scenario_digest"]
    json.dumps(first, allow_nan=False)


def test_missing_ledger_is_explicitly_unavailable_not_zero_frequency():
    report = summarize_scenarios([], innings="first")
    assert report["status"] == "UNAVAILABLE_NO_LEDGER"
    assert report["sample_count"] == 0
    assert report["scenarios"] == []
