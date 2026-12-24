"""Evidence-driven coverage for the 21 additional match scenarios.

All facts are controlled engineering fixtures, not real player observations or
predictive validation. Positive cases use a replay-verified simulator ledger.
"""
import copy
import numpy as np
import pytest

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.event_model import DISMISSALS
from gl_engine.intelligence.match_scenarios import EVIDENCE_FIELDS, evaluate_match, registry
from gl_engine.intelligence.match_ledger import audit_innings

IDS = ("08", "13", "14", "16", "17", "19", "20", "21", "25", "26", "38",
       "41", "42", "43", "44", "45", "46", "47", "48", "50")
SOURCE = "controlled evidence fixture"


def base_record():
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    records = []
    BallByBallGenerativeSimulator(seed=41).simulate_match_samples(
        a, b, n_sims=1, ledger_sink=records.append)
    return records[0], {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}


def replay_players(record, teams):
    record = copy.deepcopy(record)
    for side, opponent, innings in (("A", "B", record["innings"][0]), ("B", "A", record["innings"][1])):
        replay = audit_innings(innings["deliveries"], teams[side], teams[opponent], match_format="T20",
                               target=innings["target"], fielding_ids=teams[opponent], wicketkeeper=f"{opponent.lower()}0",
                               max_overs=innings.get("conditions", {}).get("overs_effective"))
        innings["players"] = replay["players"]
    return record, teams


def source(**fields):
    return {"source": SOURCE, **fields}


def test_catalog_all_fifty_have_evidence_conditional_execution():
    assert set(EVIDENCE_FIELDS) == set(IDS)
    assert len(registry()["scenarios"]) == 50
    for row in registry()["scenarios"]:
        assert row["implementation"] != "UNMAPPED_REQUIRES_ADDITIONAL_EVIDENCE"
    record, teams = base_record()
    result = evaluate_match(record, teams=teams)
    assert {row["scenario_id"] for row in result["unavailable_scenarios"]} == set(IDS)
    assert not result["unmapped_scenario_ids"]
    assert all(row["missing_fields"] for row in result["unavailable_scenarios"])


def test_promotion_left_right_star_and_underdog():
    record, teams = replay_players(*base_record())
    a, b = record["innings"]
    view = a
    order = view["batting_order"]
    promoted = order[3]
    stars = order[0]
    assert view["players"][stars]["runs"] == 0 and view["players"][stars]["out"]
    evidence = {
        "08": source(side="A", player_id=promoted, expected_position=9),
        "13": source(batting_hands={order[1]: "L", order[2]: "R"}),
        "14": source(star_player_ids=[stars]),
        "38": source(underdog_side="A"),
    }
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    for identifier in evidence:
        assert identifier in result["scenario_ids"]
    assert any(promoted in row["beneficiary_player_ids"] for row in result["labels"] if row["scenario_id"] == "08")
    assert any(row["details"]["failed_star_id"] == stars for row in result["labels"] if row["scenario_id"] == "14")
    assert any(row["details"]["underdog_side"] == "A" for row in result["labels"] if row["scenario_id"] == "38")


def tracking_record(dismissal_kind="caught", short_over=False):
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    class Dismissals:
        def conditional_probabilities(self, phase, venue=None):
            return {kind: float(kind == dismissal_kind) for kind in DISMISSALS}
    def fielding(request):
        return request.wicketkeeper
    def model(**kwargs):
        if dismissal_kind == "caught" and (kwargs["batter_id"].endswith(("0", "1"))
                                           or kwargs["batter_id"].endswith("3")
                                           and kwargs["wickets"] < 2):
            return np.array([0., 0., 0., 0., 0., 0., 1., 0., 0.])
        if dismissal_kind == "stumped" and (kwargs["batter_id"].endswith(("0", "1", "2"))
                                            or kwargs["legal_balls"] in (36, 48)
                                            and kwargs["batter_id"].endswith(("3", "5"))):
            return np.array([0., 0., 0., 0., 0., 0., 1., 0., 0.])
        return np.array([0., 0., 0., 0., 1., 0., 0., 0., 0.])
    records = []
    BallByBallGenerativeSimulator(seed=42, delivery_model=model, dismissal_model=Dismissals(),
                                  fielding_model=fielding, wicketkeeper="a0").simulate_match_samples(
        a, b, n_sims=1, bowling_attack_a=a[5:], bowling_attack_b=b[5:],
        wicketkeeper_b="b0", fielding_xi_a=[p["id"] for p in a], fielding_xi_b=[p["id"] for p in b],
        ledger_sink=records.append, **({"overs_distribution": {10: 1}} if short_over else {}))
    return records[0], {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}


def test_swing_seam_and_directional_boundary_tracking():
    record, teams = tracking_record()
    deliveries = record["innings"][0]["deliveries"]
    tracking = [{"batting_side": "A", "legal_after": i, "swing_degrees": 1.2, "seam_degrees": .9}
                for i in (1, 2, 3)]
    boundaries = []
    for side, innings in (("A", record["innings"][0]), ("B", record["innings"][1])):
        for event in innings["deliveries"][:4]:
            if event["outcome"] == "4":
                boundaries.append({"batting_side": side, "legal_after": event["legal_after"],
                                   "direction": "LEG", "boundary_runs": 4})
    evidence = {
        "16": source(deliveries=[{key: value for key, value in row.items() if key != "seam_degrees"} for row in tracking]),
        "17": source(deliveries=[{key: value for key, value in row.items() if key != "swing_degrees"} for row in tracking]),
        "45": source(boundary_dimensions={"leg_side_m": 60, "off_side_m": 70}, deliveries=boundaries),
    }
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert {"16", "17", "45"} <= set(result["scenario_ids"])
    assert any("b5" in row["beneficiary_player_ids"] for row in result["labels"] if row["scenario_id"] == "16")
    assert any("a2" in row["beneficiary_player_ids"] for row in result["labels"] if row["scenario_id"] == "45")


def scripted_record(wickets, schedule_b, dismissal_kind="bowled"):
    a = [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
    class Dismissals:
        def conditional_probabilities(self, phase, venue=None):
            return {kind: float(kind == dismissal_kind) for kind in DISMISSALS}
    def model(**kwargs):
        wicket = kwargs["legal_balls"] in wickets
        return np.array([0., 0., 0., 0., 1. if not wicket else 0., 0., 1. if wicket else 0., 0., 0.])
    sim = BallByBallGenerativeSimulator(seed=7, delivery_model=model, dismissal_model=Dismissals())
    first = {"deliveries": [], "bowling_overs": [], "dismissals": []}
    sim.simulate_innings(a, b[5:], bowling_schedule=schedule_b, trace=first)
    second = {"deliveries": [], "bowling_overs": [], "dismissals": []}
    sim.simulate_innings(b, a[5:], target=first["runs"] + 1,
                         bowling_schedule=["a5", "a6", "a7", "a8", "a9"] * 4, trace=second)
    record = {"format": "T20", "player_ids": [p["id"] for p in a + b], "innings": [first, second]}
    return record, {"A": [p["id"] for p in a], "B": [p["id"] for p in b]}


def test_spin_wrist_matchup_and_part_time_bowling():
    schedule = ["b6", "b7", "b8", "b9", "b10", "b6", "b5", "b7", "b5", "b8", "b5", "b9", "b5", "b6", "b7", "b8", "b9", "b10", "b7", "b8"]
    assert (len(schedule) == 20 and all(schedule.count(pid) <= 4 for pid in set(schedule))
            and all(a != b for a, b in zip(schedule, schedule[1:])))
    record, teams = scripted_record({0, 36, 48}, schedule)
    primary = "b5"
    other = "b6"
    evidence = {
        "19": source(bowling_styles={primary: "off_spin"}),
        "20": source(bowling_styles={primary: "wrist_spin"}),
        "21": source(bowling_styles={primary: "left_arm_unorthodox"},
                     batting_hands={pid: "R" for pid in teams["A"]},
                     favorable_batter_hands={primary: ["R"]}),
        "25": source(expected_max_overs={primary: 0, other: 0}),
    }
    primary_middle = [event for event in record["innings"][0]["deliveries"]
                      if event["bowler"] == primary and 36 < event["legal_after"] <= 90]
    assert sum(event["outcome"] == "WICKET" for event in primary_middle) >= 2
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert {"19", "20", "21", "25"} <= set(result["scenario_ids"])
    assert any(row["details"]["wrist_spin_wickets"] >= 1 for row in result["labels"] if row["scenario_id"] == "20")


def test_expensive_wicketless_primary_bowler():
    schedule = ["b5", "b6", "b5", "b6", "b5", "b6"] + ["b7", "b8", "b9", "b10"] * 3 + ["b7", "b5"]
    record, teams = scripted_record({36, 42}, schedule)
    record, teams = replay_players(record, teams)
    primary = "b5"
    assert record["innings"][0]["players"][primary]["legal_balls"] == 24
    assert record["innings"][0]["players"][primary]["wickets"] == 0
    assert record["innings"][0]["players"][primary]["conceded"] >= 40
    evidence = {"26": source(primary_bowler_ids=[primary])}
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert "26" in result["scenario_ids"]
    row = next(row for row in result["labels"] if row["scenario_id"] == "26")
    assert row["details"]["expensive_wicketless_bowler"] == primary
    assert row["beneficiary_player_ids"] == ["b7", "b8"]


def test_weather_shortened_and_dls_recalculation_are_explicit():
    record, teams = tracking_record(short_over=True)
    target = record["innings"][1]["target"]
    evidence = {
        "41": source(heavy_dew=True),
        "42": source(pitch_condition="DRY_DETERIORATING"),
        "43": source(reason="RAIN", effective_overs=10),
        "44": source(method="DLS", original_target=181, revised_target=target,
                     effective_overs=10, resources_available=.55),
    }
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert {"41", "42", "43", "44"} <= set(result["scenario_ids"])
    calc = result["recalculations"]["44"]
    assert calc["revised_target"] == target
    assert calc["dls_table_fitted"] is False
    assert calc["balls_remaining"] >= 0
    bad = copy.deepcopy(evidence)
    bad["44"]["revised_target"] += 1
    with pytest.raises(ValueError, match="actual revised chase target"):
        evaluate_match(record, teams=teams, scenario_evidence=bad)


def test_impact_and_workload_redistribution():
    record, teams = replay_players(*tracking_record())
    innings = record["innings"][0]
    pid = innings["batting_order"][2]
    assert innings["players"][pid]["balls"] > 0
    bowler = next(pid for pid, row in innings["players"].items() if pid in teams["B"] and 0 < row["legal_balls"] < 24)
    actual_balls = innings["players"][bowler]["legal_balls"]
    evidence = {
        "46": source(side="A", player_id=pid, replaced_player_id="a10",
                     expected_participant=False, actual_role="BAT"),
        "47": source(reductions=[{"player_id": bowler, "kind": "REDUCED_WORKLOAD",
                                   "expected_balls": 24, "actual_balls": actual_balls,
                                   "unit": "BOWLING_DELIVERIES"}]),
    }
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert {"46", "47"} <= set(result["scenario_ids"])
    assert any(row["details"]["role_recalculated"] for row in result["labels"] if row["scenario_id"] == "46")
    assert any(row["details"]["redistribution_opportunity"] > 0 for row in result["labels"] if row["scenario_id"] == "47")


def test_keeper_catch_cluster_and_bowling_change():
    record, teams = tracking_record()
    catches = []
    for side, innings in (("A", record["innings"][0]), ("B", record["innings"][1])):
        for event in innings["deliveries"]:
            if event.get("dismissal_kind") == "caught":
                catches.append({"batting_side": side, "legal_after": event["legal_after"],
                                "fielder_id": event["fielding_attribution"], "bowler_id": event["bowler"]})
    assert len(catches) >= 4
    actual = record["innings"][0]["deliveries"][0]["bowler"]
    alternative = next(pid for pid in teams["B"] if pid != actual)
    evidence = {
        "48": source(wicketkeepers={"A": "a0", "B": "b0"}, caught_behind=catches),
        "50": source(expected={"B": {"opening_bowler_ids": [alternative], "death_bowler_ids": [alternative]}}),
    }
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert {"48", "50"} <= set(result["scenario_ids"])
    assert any("b0" in row["beneficiary_player_ids"] for row in result["labels"] if row["scenario_id"] == "48")
    assert any(actual in row["beneficiary_player_ids"] for row in result["labels"] if row["scenario_id"] == "50")


def test_incomplete_or_contradictory_evidence_fails_closed():
    record, teams = base_record()
    with pytest.raises(ValueError, match="supported scenario IDs"):
        evaluate_match(record, teams=teams, scenario_evidence={"99": {"source": SOURCE}})
    with pytest.raises(ValueError, match="unknown players"):
        evaluate_match(record, teams=teams, scenario_evidence={"19": source(bowling_styles={"unknown": "off_spin"})})
    evidence = {"08": {"source": SOURCE, "side": "A"}}
    result = evaluate_match(record, teams=teams, scenario_evidence=evidence)
    assert next(row for row in result["unavailable_scenarios"] if row["scenario_id"] == "08") == {"scenario_id": "08", "missing_fields": ["expected_position", "player_id"]}


def test_nan_evidence_and_stumping_without_keeper_fail_closed():
    record, teams = tracking_record()
    with pytest.raises(ValueError, match="swing_degrees"):
        evaluate_match(record, teams=teams, scenario_evidence={
            "16": source(deliveries=[{"batting_side": "A", "legal_after": 1, "swing_degrees": float("nan")}])})
    record, teams = tracking_record("stumped")
    with pytest.raises(ValueError, match="wicketkeeper"):
        evaluate_match(record, teams=teams)


def test_additional_evaluation_does_not_modify_saved_ledger():
    record, teams = base_record()
    original = copy.deepcopy(record)
    evaluate_match(record, teams=teams, scenario_evidence={"41": source(heavy_dew=True)})
    assert record == original
