"""Scenario-to-lineup integration, using controlled ledger evidence only."""
import numpy as np

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.match_scenarios import evaluate_match
from gl_engine.intelligence.scenario_reporting import summarize_matches
from gl_engine.intelligence.bbl_gl_joint import optimize_joint


def replay_record():
    a = [{"id": f"a{i}", "role": ("WK", "BAT", "AR", "BOWL")[i % 4]} for i in range(11)]
    b = [{"id": f"b{i}", "role": ("WK", "BAT", "AR", "BOWL")[i % 4]} for i in range(11)]
    records = []
    BallByBallGenerativeSimulator(seed=17).simulate_match_samples(a, b, n_sims=1, ledger_sink=records.append)
    return records[0], a, b


def test_scenario_summary_has_frequency_uncertainty_and_opportunity():
    record, a, b = replay_record()
    teams = {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}
    evaluated = evaluate_match(record, teams=teams)
    report = summarize_matches([evaluated], registry=evaluated["registry"])
    assert report["sample_count"] == 1
    assert report["calibrated"] is False
    assert len(report["scenarios"]) == 50
    assert all("frequency" in row and "mcse" in row for row in report["scenarios"])
    assert report["unavailable_scenarios"]
    opportunities = report["player_opportunities"]
    assert opportunities
    assert all(row["scenario_count"] >= 1 and row["beneficiary_scenario_ids"] for row in opportunities.values())


def test_scenario_opportunity_changes_joint_shortlist_without_fake_probabilities():
    record, a, b = replay_record()
    teams = {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}
    evaluated = evaluate_match(record, teams=teams)
    summary = summarize_matches([evaluated], registry=evaluated["registry"])
    ids = [p["id"] for p in a + b]
    pool = [dict(id=p["id"], name=p["id"], side="A" if i < 11 else "B", role=p["role"], credits=8.,
                 ownership=50., captain_ownership=5., vice_ownership=3., eligible=True, source="controlled")
            for i, p in enumerate(a + b)]
    rules = dict(source="controlled", credit_budget=100, max_per_side=10,
                 role_limits={"WK": [1, 5], "BAT": [1, 5], "AR": [1, 5], "BOWL": [1, 5]},
                 captain_multiplier=2, vice_multiplier=1.5)
    samples = np.random.default_rng(4).normal(35, 12, (48, 22))
    result = optimize_joint(samples, ids, pool, rules, shortlist=5, credit_policy="EXPLICIT",
                            scenario_intelligence=summary)
    assert result["scenario_intelligence"]["status"] == "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES"
    assert result["scenario_opportunity_applied"] is True
    assert result["constraints_verified"]
