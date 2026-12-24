"""Behavioral tests for the versioned 30-scenario delivery-ledger registry."""
import json

import pytest

from gl_engine.intelligence.scenario_registry import (
    DEFINITIONS,
    REGISTRY,
    ScenarioRegistry,
    ScenarioThresholds,
)


def ledger(n=120, runs_per_ball=1, wicket_balls=(), boundary_balls=()):
    runs = wickets = 0
    result = []
    for index in range(n):
        previous_runs, previous_wickets = runs, wickets
        runs += 6 if index in boundary_balls else runs_per_ball
        if index in wicket_balls:
            wickets += 1
        result.append({
            "legal_before": index, "legal_after": index + 1,
            "runs_before": previous_runs, "runs_after": runs,
            "wickets_before": previous_wickets, "wickets_after": wickets,
            "batter": "p1" if index < 60 else "p2", "bowler": "b1", "outcome": "1",
        })
    return result


def test_exactly_thirty_unique_serializable_scenarios():
    assert len(DEFINITIONS) == 30
    assert len({identifier for identifier, _, _ in DEFINITIONS}) == 30
    assert REGISTRY.version == "v1"
    document = REGISTRY.to_dict()
    assert document["count"] == 30
    assert json.loads(json.dumps(document)) == document
    assert REGISTRY.digest == ScenarioRegistry().digest


def test_registry_digest_changes_when_thresholds_change():
    changed = ScenarioRegistry(ScenarioThresholds(powerplay_domination_runs=80))
    assert changed.digest != REGISTRY.digest


def test_every_scenario_can_be_evaluated_without_length_guessing():
    for identifier, scope, predicate in DEFINITIONS:
        for innings in ("first", "second"):
            value = predicate(ledger(), 121, REGISTRY.thresholds, REGISTRY.thresholds)
            assert type(value) is bool, identifier


def test_physical_extras_do_not_advance_legal_windows():
    rows = [{"legal_before": 0, "legal_after": 0, "runs_before": 0, "runs_after": 1,
             "wickets_before": 0, "wickets_after": 0, "outcome": "WIDE"},
            {"legal_before": 0, "legal_after": 1, "runs_before": 1, "runs_after": 1,
             "wickets_before": 0, "wickets_after": 0, "outcome": "0"}]
    assert "first_six_legal_balls" not in REGISTRY.match_labels(rows)


def test_early_all_out_is_not_confused_with_full_overs_not_out():
    rows = ledger(80, wicket_balls=tuple(range(0, 80, 8)))
    labels = REGISTRY.match_labels(rows, innings="first")
    assert "not_out_probability" not in labels
    assert "first_sixty_legal_balls" in labels
    assert "first_thirty_six_legal_balls" in labels


def test_second_innings_tie_and_all_out_failure_have_scenario_support():
    tie = ledger()
    assert "chase_outcomes" in REGISTRY.match_labels(tie, innings="second", target=121)
    assert "chase_outcomes" not in REGISTRY.match_labels(tie, innings="first", target=121)
    failed = ledger(80, wicket_balls=tuple(range(0, 80, 8)))
    assert "chase_outcomes" in REGISTRY.match_labels(failed, innings="second", target=121)


def test_chase_pressure_close_finish_and_early_win():
    pressure = ledger(110)
    assert "chase_outcomes" in REGISTRY.match_labels(pressure, innings="second", target=240)
    close = ledger(118, runs_per_ball=1)
    assert "chase_outcomes" in REGISTRY.match_labels(close, innings="second", target=121)
    early = ledger(50, runs_per_ball=4)
    assert "chase_outcomes" in REGISTRY.match_labels(early, innings="second", target=121)


def test_consecutive_and_wicketless_spells_are_not_always_true():
    quiet = ledger(24)
    labels = REGISTRY.match_labels(quiet)
    assert "consecutive_wickets" not in labels
    assert "wicketless_partnership" in labels
    consecutive = ledger(24, wicket_balls=(3, 4))
    assert "consecutive_wickets" in REGISTRY.match_labels(consecutive)


def test_powerplay_and_death_acceleration_use_runs_not_ball_counts():
    flat = ledger()
    assert "powerplay_domination" not in REGISTRY.match_labels(flat)
    attacking = ledger(runs_per_ball=2)
    assert "powerplay_domination" in REGISTRY.match_labels(attacking)
    assert "death_acceleration" in REGISTRY.match_labels(attacking)
    assert "middle_over_acceleration" in REGISTRY.match_labels(attacking)


def test_threshold_artifact_changes_powerplay_label():
    rows = ledger(36, runs_per_ball=2)
    strict = ScenarioRegistry(ScenarioThresholds(powerplay_domination_runs=80))
    assert "powerplay_domination" not in strict.match_labels(rows)


def test_boundary_and_recovery_scenarios_derive_from_partnership_state():
    rows = ledger(60, wicket_balls=(10,), boundary_balls=tuple(range(11, 20)))
    assert "partnership_boundaries" in REGISTRY.match_labels(rows)
    assert "recovery_after_wickets" in REGISTRY.match_labels(rows)


def test_innings_scope_is_explicit():
    labels = REGISTRY.match_labels(ledger(), innings="second", target=121)
    assert "chase_outcomes" in labels
    assert "opening_survival" not in labels
    with pytest.raises(ValueError, match="innings"):
        REGISTRY.match_labels([], innings="unknown")



def test_extended_50_scenario_registry_preserves_v1_and_adds_20():
    from gl_engine.intelligence.scenario_registry import EXTENDED_50_DEFINITIONS, REGISTRY_50

    assert len(EXTENDED_50_DEFINITIONS) == 50
    assert len({identifier for identifier, _, _ in EXTENDED_50_DEFINITIONS}) == 50
    doc = REGISTRY_50.to_dict()
    assert doc["count"] == 50
    assert doc["version"] == "v2-50"
    for identifier, scope, predicate in EXTENDED_50_DEFINITIONS:
        for innings in ("first", "second"):
            assert type(predicate(ledger(), 150, REGISTRY_50.thresholds, REGISTRY_50.thresholds)) is bool, identifier
