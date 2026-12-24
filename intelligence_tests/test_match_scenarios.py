"""Controlled ledger tests; no claim of scenario calibration or player benefit."""
import copy

import pytest

from gl_engine.intelligence.match_scenarios import evaluate_match, registry


def simulated_record():
    from gl_engine.ball_simulator import BallByBallGenerativeSimulator
    from gl_engine.intelligence.event_model import DISMISSALS
    import numpy as np
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    class Dismissals:
        def conditional_probabilities(self, phase, venue=None):
            return {kind: float(kind == "bowled") for kind in DISMISSALS}
    def early_then_normal(**kwargs):
        legal = kwargs["legal_balls"]
        wickets = kwargs["wickets"]
        values = np.array([0., 0., 0., 0., 0., 1., 0., 0., 0.])
        if legal in (0, 7) or 12 <= legal < 18 and wickets < 3:
            values[6] = 1
        return values
    records = []
    BallByBallGenerativeSimulator(seed=17, delivery_model=early_then_normal,
                                  dismissal_model=Dismissals()).simulate_match_samples(
        a, b, n_sims=1, ledger_sink=records.append)
    return records[0], {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}


def test_catalog_is_complete_ordered_and_explicitly_bounded():
    document = registry()
    assert document["count"] == 50
    assert [row["id"] for row in document["scenarios"]] == [f"{i:02d}" for i in range(1, 51)]
    assert next(row for row in document["scenarios"] if row["id"] == "44")["implementation"].startswith("UNAVAILABLE")
    assert len(document["digest"]) == 64


def test_real_simulator_ledger_emits_both_directions_and_composable_labels():
    # An independently replayed innings drives the test instead of manually
    # declaring scenario outcomes. Team A is always the batting-first side.
    from gl_engine.ball_simulator import BallByBallGenerativeSimulator
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    records = []
    BallByBallGenerativeSimulator(seed=17).simulate_match_samples(
        a, b, n_sims=1, ledger_sink=records.append,
        pitch_weights={"DRY_TURNER": 1}, dew_probability=1, overs_distribution={10: 1})
    result = evaluate_match(records[0], teams={"A": [p["id"] for p in a], "B": [p["id"] for p in b]})
    assert result["winner"] in ("A", "B", "TIE")
    assert not {"41", "42", "43"} & set(result["scenario_ids"])
    assert {"41", "42", "43", "44"} <= {row["scenario_id"] for row in result["unavailable_scenarios"]}
    assert all(row["bowling_side"] == ("B" if row["batting_side"] == "A" else "A")
               for row in result["labels"] if row["batting_side"] is not None)
    # Both directions are evaluated; neither side receives a fabricated label.
    assert "44" in {row["scenario_id"] for row in result["unavailable_scenarios"]}
    assert result["status"].startswith("DESCRIPTIVE")


def test_early_wickets_opening_failure_and_dismissal_bonus_compose():
    record, teams = simulated_record()
    result = evaluate_match(record, teams=teams)
    labels = {(row["scenario_id"], row["batting_side"]) for row in result["labels"]}
    assert {("03", "A"), ("05", "A")} <= labels
    assert ("04", "A") in labels
    assert any(row["scenario_id"] == "03" and "a2" in row["beneficiary_player_ids"] for row in result["labels"])
    assert ("28", "A") in labels
    assert len(result["labels"]) > len(result["scenario_ids"])


def test_reject_unverified_order_or_wrong_side_instead_of_guessing():
    from gl_engine.ball_simulator import BallByBallGenerativeSimulator
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    records = []
    BallByBallGenerativeSimulator(seed=17).simulate_match_samples(a, b, n_sims=1, ledger_sink=records.append)
    teams = {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}
    record = records[0]
    with pytest.raises(ValueError, match="Verified"):
        bad = copy.deepcopy(record)
        bad["innings"][0]["ledger_verified"] = False
        evaluate_match(bad, teams=teams)
    bad = copy.deepcopy(record)
    bad["innings"][0]["batting_order"] = list(reversed(teams["A"]))
    with pytest.raises(ValueError, match="Verified"):
        evaluate_match(bad, teams=teams)
    with pytest.raises(ValueError, match="identities|teams"):
        evaluate_match(record, teams={"A": teams["A"], "B": teams["A"]})


def test_unknown_dismissal_types_do_not_create_bowler_beneficiaries():
    from gl_engine.ball_simulator import BallByBallGenerativeSimulator
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    records = []
    BallByBallGenerativeSimulator(seed=17).simulate_match_samples(a, b, n_sims=1, ledger_sink=records.append)
    teams = {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}
    result = evaluate_match(records[0], teams=teams)
    assert not any(row["scenario_id"] in ("03", "05", "28", "49") for row in result["labels"])
    for side in ("A", "B"):
        early = next(row for row in result["labels"] if row["scenario_id"] == "04" and row["batting_side"] == side)
        assert early["beneficiary_player_ids"] == [f"{side.lower()}2", f"{side.lower()}3"]
    assert "28" in result["conditionally_evaluated_scenario_ids"]
    assert "44" in {row["scenario_id"] for row in result["unavailable_scenarios"]}


def test_every_label_references_only_the_explicit_players():
    record, teams = simulated_record()
    result = evaluate_match(record, teams=teams)
    allowed = set(teams["A"] + teams["B"])
    for row in result["labels"]:
        assert set(row["beneficiary_player_ids"]) <= allowed
    assert result["registry"]["count"] == 50
    assert len(result["unmapped_scenario_ids"]) + len(result["conditionally_evaluated_scenario_ids"]) + len(result["executable_scenario_ids"]) == 50
