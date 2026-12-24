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
                            scenario_intelligence=summary, include_hidden_gems=True)
    assert result["scenario_intelligence"]["status"] == "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES"
    assert result["scenario_opportunity_applied"] is True
    assert result["constraints_verified"]
    assert result["hidden_gems"]["rank_probability_calibrated"] is False
    assert result["cvc_metrics"]["captain_id"] == result["captain"]
    assert result["cvc_metrics"]["vice_captain_id"] == result["vice_captain"]


def test_pipeline_uses_actual_simulated_batting_order(tmp_path, monkeypatch):
    fixture_data = {
        "match_id": "scenario-order", "match_date": "2026-12-24", "gender": "male", "format": "T20",
        "source": "controlled batting-order regression", "team_a": replay_record()[1], "team_b": replay_record()[2],
    }
    for side in ("team_a", "team_b"):
        fixture_data[side] = [{**p, "name": p["id"]} for p in fixture_data[side]]
        fixture_data["bowling_attack_" + side[-1].lower()] = [p["id"] for p in fixture_data[side]]
    from gl_engine.intelligence.delivery import train, save_json
    from gl_engine.intelligence.evidence import VERSION
    from intelligence_tests.test_direct_execution import archive
    save_json(tmp_path / "male.json", train(archive(tmp_path), gender="male"))
    players = fixture_data["team_a"] + fixture_data["team_b"]
    evidence = {"version": VERSION, "gender": "male", "as_of": "2024-03-01", "matches": 3,
                "archive_sha256": "a" * 64, "registry_sha256": None,
                "aliases": {p["name"].lower(): [p["id"]] for p in players},
                "players": {p["id"]: {"positions": [0] * 11, "bat_innings": 1, "bowl_innings": 1,
                                      "all_bowl_innings": 1, "legal_balls": 24, "all_legal_balls": 24} for p in players}}
    save_json(tmp_path / "male-evidence.json", evidence)
    from gl_engine.intelligence.pipeline import Fixture, analyze_fixture
    forwarded = []
    real_evaluate = evaluate_match

    def capture_order(record, *, teams, scenario_evidence=None):
        forwarded.append((teams, record))
        return real_evaluate(record, teams=teams, scenario_evidence=scenario_evidence)

    monkeypatch.setattr("gl_engine.intelligence.match_scenarios.evaluate_match", capture_order)
    report = analyze_fixture(Fixture.model_validate(fixture_data), directory=tmp_path, n_sims=2,
                             allow_population_prior=True, include_samples=True, audit_ledgers=True, persist=False)
    assert report["audited_innings"] == 4
    assert report["scenario_intelligence"]["sample_count"] == 2
    assert len(forwarded) == 2
    for teams, record in forwarded:
        assert teams == {"A": record["innings"][0]["batting_order"],
                         "B": record["innings"][1]["batting_order"]}
        assert teams["A"] != [p["id"] for p in fixture_data["team_a"]]
