"""Fifty-scenario research contract over an audited two-innings delivery ledger.

Observable events compose and are emitted independently for each batting side.
Conditions and tactical events without evidence stay unmapped. Frequencies derived
from these labels are not calibrated probabilities or proof of player benefit.
"""
from collections import defaultdict
import hashlib
import json

from .match_ledger import audit_innings

VERSION = "disha.gl.scenario-contract.v2"

# id, name, required evidence. Numeric IDs are stable research-spec identifiers.
CATALOG = [
    ("01", "both_openers_dominate", "delivery_ledger"),
    ("02", "one_opener_century", "delivery_ledger"),
    ("03", "first_over_wicket", "delivery_ledger"),
    ("04", "both_openers_fail", "delivery_ledger"),
    ("05", "powerplay_collapse", "delivery_ledger"),
    ("06", "middle_order_recovery", "delivery_ledger"),
    ("07", "middle_order_collapse", "delivery_ledger"),
    ("08", "unexpected_batting_promotion", "expected_order_and_promotion_evidence"),
    ("09", "lower_order_rescue", "delivery_ledger"),
    ("10", "explosive_finishing", "delivery_ledger"),
    ("11", "single_batter_carries_innings", "delivery_ledger"),
    ("12", "contributions_distributed_equally", "delivery_ledger"),
    ("13", "left_right_partnership_dominates", "player_handedness_and_partnership_ledger"),
    ("14", "opposition_star_batter_fails", "pre_match_star_designation_and_delivery_ledger"),
    ("15", "both_teams_score_200_plus", "delivery_ledger"),
    ("16", "early_swing", "ball_tracking_or_swing_evidence"),
    ("17", "seam_movement", "ball_tracking_or_seam_evidence"),
    ("18", "powerplay_wicket_cluster", "delivery_ledger"),
    ("19", "spin_dominated_middle_overs", "bowler_style_evidence"),
    ("20", "wrist_spinner_breakthrough", "bowler_style_evidence"),
    ("21", "left_arm_spin_matchup", "bowler_style_and_batter_handedness"),
    ("22", "death_over_collapse", "delivery_ledger"),
    ("23", "last_over_three_wicket_event", "delivery_ledger"),
    ("24", "four_or_five_wicket_haul", "delivery_ledger"),
    ("25", "part_time_bowler_unexpected_overs", "expected_workload_and_bowling_allocation"),
    ("26", "main_bowler_expensive_wicketless", "expected_primary_bowler_and_delivery_ledger"),
    ("27", "dot_ball_domination", "delivery_ledger"),
    ("28", "bowled_lbw_heavy_dismissals", "dismissal_type_ledger"),
    ("29", "defending_low_total", "delivery_ledger"),
    ("30", "tail_exposed_early", "delivery_ledger"),
    ("31", "team_a_dominates_completely", "delivery_ledger"),
    ("32", "team_b_dominates_completely", "delivery_ledger"),
    ("33", "small_target_chased_comfortably", "delivery_ledger"),
    ("34", "successful_200_plus_chase", "delivery_ledger"),
    ("35", "failed_high_chase", "delivery_ledger"),
    ("36", "both_teams_collapse", "delivery_ledger"),
    ("37", "last_ball_thriller", "delivery_ledger"),
    ("38", "underdog_dominates", "pre_match_underdog_designation"),
    ("39", "strong_first_innings_weak_defence", "delivery_ledger"),
    ("40", "low_scoring_close_contest", "delivery_ledger"),
    ("41", "heavy_dew", "observed_dew_condition"),
    ("42", "dry_deteriorating_pitch", "observed_pitch_condition"),
    ("43", "rain_shortened_match", "effective_overs_evidence"),
    ("44", "dls_adjusted_chase", "dls_resource_and_target_revision_evidence"),
    ("45", "unequal_boundary_dimensions", "directional_boundary_and_venue_dimensions"),
    ("46", "unexpected_impact_player", "substitution_and_expected_participant_evidence"),
    ("47", "injury_or_reduced_workload", "availability_and_workload_change_evidence"),
    ("48", "wicketkeeper_catch_cluster", "wicketkeeper_identity_and_caught_behind_evidence"),
    ("49", "multiple_stumpings", "dismissal_type_ledger"),
    ("50", "tactical_bowling_order_change", "expected_and_actual_bowling_allocation"),
]
assert [row[0] for row in CATALOG] == [f"{i:02d}" for i in range(1, 51)]
from .scenario_evidence import EVIDENCE_FIELDS, evaluate_additional

# Every ID is executable when its declared evidence is present. Missing evidence
# is per-scenario unavailability, never an observation that the event did not occur.
UNMAPPED = set()
CONDITIONAL = {row[0] for row in CATALOG if row[0] in EVIDENCE_FIELDS or row[0] in {"28", "49"}}


def registry():
    assert not UNMAPPED & CONDITIONAL
    assert len(UNMAPPED | CONDITIONAL | {row[0] for row in CATALOG if row[2] == "delivery_ledger"}) == 50
    return {"schema": VERSION, "count": len(CATALOG), "scenarios": [
        {"id": identifier, "name": name, "required_evidence": evidence,
         "implementation": "UNAVAILABLE_UNTIL_SOURCE_EVIDENCE_SUPPLIED" if identifier in EVIDENCE_FIELDS
         else "CONDITIONAL_ON_REPRESENTED_EVIDENCE" if identifier in CONDITIONAL
         else "EXECUTABLE_LEDGER_LABEL"}
        for identifier, name, evidence in CATALOG],
        "digest": hashlib.sha256(json.dumps(CATALOG, separators=(",", ":")).encode()).hexdigest()}


def _window(events, start, end):
    selected = [event for event in events if start < event.get("legal_after", event.get("legal_before", 0)) <= end
                and event.get("legal_after", 0) > event.get("legal_before", 0)]
    return {"runs": sum(event["runs_after"] - event["runs_before"] for event in selected),
            "wickets": sum(event["wickets_after"] - event["wickets_before"] for event in selected),
            "events": selected}


def _wicket_bowlers(events):
    return [event["bowler"] for event in events
            if event["wickets_after"] > event["wickets_before"]
            and event.get("dismissal_kind") not in (None, "run out")]


def _batting_events(view, side, bowling, match):
    events = view["deliveries"]
    order = view["batting_order"]
    stats = view["players"]
    total = view["runs"]
    pp, middle, death = (_window(events, *bounds) for bounds in ((0, 36), (36, 90), (90, 120)))
    first_over = _window(events, 0, 6)
    last_over = _window(events, 114, 120)
    openers, lower = order[:2], order[6:]
    opener_runs = [stats[pid]["runs"] for pid in openers]
    bat = lambda ids: sorted(set(ids))
    bowl = lambda ids: sorted(set(ids))
    partnership = defaultdict(lambda: {"runs": 0, "balls": 0})
    dismissed = set()
    for event in events:
        if event.get("legal_after", 0) <= event.get("legal_before", 0):
            continue
        if event["batter"] in dismissed or event["non_striker"] in dismissed:
            continue  # unknown striker transition; do not infer a recovery.
        pair = tuple(sorted((event["batter"], event["non_striker"])))
        partnership[pair]["balls"] += 1
        partnership[pair]["runs"] += event["runs_after"] - event["runs_before"]
        if event["wickets_after"] > event["wickets_before"]:
            dismissed.add(event["batter"])
    recovery_pairs = [pair for pair, row in partnership.items()
                      if row["balls"] >= 12 and row["runs"] >= 30
                      and any(order.index(pid) >= 2 for pid in pair)]
    recovery_batters = {pid for pair in recovery_pairs for pid in pair}
    recovery = bool(recovery_batters)
    full_quota = [pid for pid in bowling if stats[pid]["legal_balls"] >= 24]
    dot_leaders = [pid for pid in full_quota if stats[pid]["dots"] >= 10]
    top_batting = [pid for pid in order if stats[pid]["balls"] > 0]
    batters20 = bat(pid for pid in top_batting if stats[pid]["runs"] >= 20)
    batters30 = bat(pid for pid in top_batting if stats[pid]["runs"] >= 30)
    max_batter = max(top_batting, key=lambda pid: stats[pid]["runs"]) if top_batting else None
    first_runs = match["views"]["A"]["runs"]
    second = match["views"]["B"]
    target = match["target"]
    chasing = side == "B"
    winner = match["winner"]
    checks = {
        "01": (min(opener_runs) >= 40, bat(openers)),
        "02": (max(opener_runs) >= 100, bat(pid for pid in openers if stats[pid]["runs"] >= 100)),
        "03": (first_over["wickets"] >= 1, bowl(_wicket_bowlers(first_over["events"])) + [order[2]]),
        "04": (all(stats[pid]["out"] for pid in openers), bat(order[2:4]) + bowl(_wicket_bowlers(events))),
        "05": (pp["wickets"] >= 3, bowl(_wicket_bowlers(pp["events"]))),
        "06": (recovery, bat(recovery_batters)),
        "07": (middle["wickets"] >= 3, bowl(_wicket_bowlers(middle["events"]))),
        "09": (sum(stats[pid]["runs"] for pid in lower) >= 30, bat(pid for pid in lower if stats[pid]["runs"] >= 15)),
        "10": (sum(event["runs_after"] - event["runs_before"] for event in death["events"]
                   if event["batter"] in order[4:]) >= 30,
               bat(pid for pid in order[4:] if stats[pid]["runs"] >= 25)),
        "11": (max_batter is not None and stats[max_batter]["runs"] >= max(50, total * .5), bat([max_batter])),
        "12": (len(batters20) >= 4, batters20),
        "15": (min(match["views"]["A"]["runs"], match["views"]["B"]["runs"]) >= 200, []),
        "18": (len(pp_wickets := _wicket_bowlers(pp["events"])) >= 2,
               bowl(pid for pid in set(pp_wickets) if pp_wickets.count(pid) >= 2)),
        "22": (death["wickets"] >= 3, bowl(_wicket_bowlers(death["events"]))),
        "23": (last_over["wickets"] >= 3, bowl(_wicket_bowlers(last_over["events"]))),
        "24": (any(stats[pid]["wickets"] >= 4 for pid in bowling), bowl(pid for pid in bowling if stats[pid]["wickets"] >= 4)),
        "27": (len(dot_leaders) >= 2 and sum(stats[pid]["dots"] for pid in full_quota) >= 40, bowl(dot_leaders)),
        "28": (sum(stats[pid]["bowled_lbw"] for pid in bowling) >= 2 and any("dismissal_kind" in event for event in events),
               bowl(pid for pid in bowling if stats[pid]["bowled_lbw"])),
        "30": (_window(events, 0, 72)["wickets"] >= 6, bowl(_wicket_bowlers(events))),
        "33": (chasing and target <= 131 and view["runs"] >= target and view["wickets"] <= 3
               and view["legal_balls"] <= 102, bat(openers)),
        "34": (chasing and target >= 201 and view["runs"] >= target,
               batters30),
        "37": (chasing and view["legal_balls"] == 120 and abs(view["runs"] - target) <= 5,
               bat(pid for pid in order[4:] if stats[pid]["balls"]) + bowl(_wicket_bowlers(death["events"]))),
        "39": (not chasing and total >= 180 and second["runs"] >= target,
               batters30 + bat(pid for pid, row in match["views"]["B"]["players"].items() if row["runs"] >= 30)),
        "40": (chasing and first_runs <= 150 and view["runs"] <= 150 and abs(view["runs"] - first_runs) <= 10,
               batters20 + bowl(pid for pid in bowling if stats[pid]["wickets"])),
        "49": (sum(stats[pid]["stumpings"] for pid in bowling) >= 2 and any(event.get("dismissal_kind") == "stumped" for event in events),
               sorted({pid for pid in bowling if stats[pid]["stumpings"]} |
                      {event["fielding_attribution"] for event in events
                       if event.get("dismissal_kind") == "stumped" and isinstance(event.get("fielding_attribution"), str)})),
    }
    # Winner/dominance labels use explicit match sides rather than innings direction.
    if side == winner and winner in ("A", "B"):
        margin = abs(first_runs - second["runs"])
        if margin >= 30 or (winner == "A" and second["wickets"] >= 9) or (winner == "B" and second["wickets"] <= 3):
            identifier = "31" if side == "A" else "32"
            checks[identifier] = (True, bat(pid for pid in order[:4] if stats[pid]["runs"] >= 20)
                                  + bowl(pid for pid in bowling if stats[pid]["wickets"]))
    if side == "A" and second["wickets"] >= 7 and first_runs <= 130 and second["runs"] <= 130:
        checks["36"] = (True, bowl(pid for pid in bowling if stats[pid]["wickets"]))
    return [(identifier, sorted(set(players))) for identifier, (matched, players) in checks.items() if matched]


def evaluate_match(record, *, teams, scenario_evidence=None):
    """Evaluate a simulator ledger with two explicit, disjoint batting-first XIs."""
    if not isinstance(record, dict) or set(record.get("player_ids", [])) != set(teams.get("A", []) + teams.get("B", [])):
        raise ValueError("Ledger identities must match explicit teams")
    if any(len(teams.get(side, [])) != 11 or len(set(teams[side])) != 11 for side in ("A", "B")) or set(teams["A"]) & set(teams["B"]):
        raise ValueError("Two distinct eleven-player teams required")
    if len(record.get("innings", [])) != 2:
        raise ValueError("Exactly two innings ledgers required")
    views = {}
    for side, opponent, index in (("A", "B", 0), ("B", "A", 1)):
        ledger = record["innings"][index]
        if ledger.get("ledger_verified") is not True or ledger.get("batting_order") != teams[side]:
            raise ValueError("Verified innings ledger in explicit batting order required")
        keeper = (scenario_evidence or {}).get("48", {}).get("wicketkeepers", {}).get(opponent)
        if any(event.get("dismissal_kind") == "stumped" for event in ledger["deliveries"]) and keeper is None:
            raise ValueError("Stumping replay requires explicit wicketkeeper evidence")
        replay = audit_innings(ledger["deliveries"], teams[side], teams[opponent],
                               match_format=record.get("format", "T20"),
                               target=ledger.get("target"), fielding_ids=teams[opponent],
                               max_overs=ledger.get("conditions", {}).get("overs_effective"),
                               wicketkeeper=keeper)
        replay["deliveries"] = ledger["deliveries"]
        views[side] = replay
    target = views["A"]["runs"] + 1
    winner = "B" if views["B"]["runs"] >= target else "TIE" if views["B"]["runs"] == target - 1 else "A"
    match = {"views": views, "target": target, "winner": winner}
    labels = []
    for side, opponent in (("A", "B"), ("B", "A")):
        for identifier, players in _batting_events(views[side], side, teams[opponent], match):
            if identifier == "36":
                players = sorted({pid for pid, row in views["A"]["players"].items()
                                  if pid in teams["B"] and row["wickets"]} |
                                 {pid for pid, row in views["B"]["players"].items()
                                  if pid in teams["A"] and row["wickets"]})
            if identifier == "15":
                players = sorted({pid for view in views.values() for pid, row in view["players"].items()
                                  if row["runs"] >= 20 or row["wickets"] >= 2})
            labels.append({"scenario_id": identifier, "batting_side": side, "bowling_side": opponent,
                           "beneficiary_player_ids": players,
                           "evidence": "OBSERVED_DELIVERY_EVENT_WITH_ROLE_OPPORTUNITY_NOT_CAUSAL_PLAYER_BENEFIT"})
    if winner == "A":
        defending = {"29": views["A"]["runs"] <= 140, "35": views["A"]["runs"] >= 180}
        for identifier, matched in defending.items():
            if matched:
                players = sorted(pid for pid, row in views["B"]["players"].items()
                                 if pid in teams["A"] and row["wickets"])
                labels.append({"scenario_id": identifier, "batting_side": "B", "bowling_side": "A",
                               "beneficiary_player_ids": players,
                               "evidence": "OBSERVED_DEFENSIVE_OUTCOME_NOT_CAUSAL_PLAYER_BENEFIT"})
    additional = evaluate_additional(record, teams, views, match, scenario_evidence)
    labels.extend(additional["labels"])
    return {"schema": VERSION, "registry": registry(), "winner": winner,
            "labels": labels, "scenario_ids": sorted({row["scenario_id"] for row in labels}),
            "unavailable_scenarios": additional["unavailable_scenarios"],
            "recalculations": additional["recalculations"],
            "unmapped_scenario_ids": sorted(UNMAPPED),
            "conditionally_evaluated_scenario_ids": sorted(CONDITIONAL),
            "executable_scenario_ids": sorted({row[0] for row in CATALOG} - UNMAPPED - CONDITIONAL),
            "status": "DESCRIPTIVE_MATCH_LABELS_NOT_CALIBRATED_PROBABILITIES",
            "limitations": ["Thresholds are configurable research conventions, not learned or validated here",
                            "Beneficiary IDs indicate observed event participation/opportunity, not guaranteed fantasy upside",
                            "Additional scenario evidence is source-attested and does not rewrite delivery probabilities",
                            "Unavailable scenarios lack required evidence; this is not a negative event observation"]}
