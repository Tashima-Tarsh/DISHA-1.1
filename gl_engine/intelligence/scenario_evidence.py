"""Source-bound evidence for match scenarios not identifiable from runs alone.

Each scenario is opt-in and independently evaluated. A supplied condition is an
observation only to the extent asserted by its source; it never rewrites a saved
ledger or changes delivery probabilities.
"""
from collections import defaultdict
import math

EVIDENCE_FIELDS = {
    "08": ("side", "player_id", "expected_position"),
    "13": ("batting_hands",),
    "14": ("star_player_ids",),
    "16": ("deliveries",),
    "17": ("deliveries",),
    "19": ("bowling_styles",),
    "20": ("bowling_styles",),
    "21": ("bowling_styles", "batting_hands", "favorable_batter_hands"),
    "25": ("expected_max_overs",),
    "26": ("primary_bowler_ids",),
    "38": ("underdog_side",),
    "41": ("heavy_dew",),
    "42": ("pitch_condition",),
    "43": ("reason", "effective_overs"),
    "44": ("method", "original_target", "revised_target", "effective_overs", "resources_available"),
    "45": ("boundary_dimensions", "deliveries"),
    "46": ("side", "player_id", "replaced_player_id", "expected_participant", "actual_role"),
    "47": ("reductions",),
    "48": ("wicketkeepers", "caught_behind"),
    "50": ("expected",),
}
SPIN = {"off_spin", "leg_spin", "left_arm_orthodox", "left_arm_unorthodox", "wrist_spin"}
WRIST_SPIN = {"leg_spin", "left_arm_unorthodox", "wrist_spin"}
LEFT_ARM_SPIN = {"left_arm_orthodox", "left_arm_unorthodox"}
STYLES = SPIN | {"left_arm_fast", "right_arm_fast", "left_arm_medium", "right_arm_medium"}


def _integer(value, low, high, name):
    if type(value) is not int or not low <= value <= high:
        raise ValueError("Invalid " + name)
    return value


def _number(value, low, high, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not low <= value <= high:
        raise ValueError("Invalid " + name)
    return float(value)


def _side(value):
    if value not in ("A", "B"):
        raise ValueError("Scenario side must be A or B")
    return value


def _other(side):
    return "B" if side == "A" else "A"


def _players(teams):
    return set(teams["A"] + teams["B"])


def _player_side(pid, teams):
    sides = [side for side in ("A", "B") if pid in teams[side]]
    if len(sides) != 1:
        raise ValueError("Evidence player must belong to one explicit team")
    return sides[0]


def _batting(view, pid):
    return view["players"][pid]


def _bowling(views, pid, teams):
    return views[_other(_player_side(pid, teams))]["players"][pid]


def _label(identifier, evidence, *, players=(), batting_side=None, bowling_side=None, **details):
    return {"scenario_id": identifier, "batting_side": batting_side, "bowling_side": bowling_side,
            "beneficiary_player_ids": sorted(set(players)), "evidence_source": evidence["source"],
            "evidence": "SOURCE_ATTESTED_SCENARIO_EVIDENCE_NOT_CAUSAL_PLAYER_BENEFIT",
            **({"details": details} if details else {})}


def _events(view, start=0, end=120):
    return [event for event in view["deliveries"]
            if start < event.get("legal_after", event.get("legal_before", 0)) <= end
            and event.get("legal_after", 0) > event.get("legal_before", 0)]


def _credited(event, pid=None):
    return (event["wickets_after"] > event["wickets_before"]
            and event.get("dismissal_kind") not in (None, "run out")
            and (pid is None or event["bowler"] == pid))


def _hands(mapping, teams):
    if not isinstance(mapping, dict) or not mapping or set(mapping) - _players(teams):
        raise ValueError("Batting-handedness evidence has unknown players")
    if any(value not in ("L", "R") for value in mapping.values()):
        raise ValueError("Batting hands must be L or R")
    return mapping


def _styles(mapping, teams):
    if not isinstance(mapping, dict) or not mapping or set(mapping) - _players(teams):
        raise ValueError("Bowling-style evidence has unknown players")
    if any(value not in STYLES for value in mapping.values()):
        raise ValueError("Unsupported bowling-style evidence")
    return mapping


def _partnerships(view):
    pairs = defaultdict(lambda: {"runs": 0, "balls": 0})
    dismissed = set()
    for event in _events(view):
        if event["batter"] in dismissed or event["non_striker"] in dismissed:
            continue
        pair = tuple(sorted((event["batter"], event["non_striker"])))
        pairs[pair]["runs"] += event["runs_after"] - event["runs_before"]
        pairs[pair]["balls"] += 1
        if event["wickets_after"] > event["wickets_before"]:
            dismissed.add(event["batter"])
    return pairs


def _delivery_rows(item, views, required):
    if not isinstance(item, list) or not item:
        raise ValueError("Nonempty scenario delivery evidence required")
    result = []
    seen = set()
    for row in item:
        if not isinstance(row, dict) or set(row) != required:
            raise ValueError("Exact scenario delivery evidence required")
        side = _side(row["batting_side"])
        legal = _integer(row["legal_after"], 1, 120, "evidence legal ball")
        key = (side, legal)
        if key in seen:
            raise ValueError("Duplicate scenario delivery evidence")
        seen.add(key)
        actual = next((event for event in _events(views[side]) if event["legal_after"] == legal), None)
        if actual is None:
            raise ValueError("Evidence delivery is absent from the legal ledger")
        result.append((side, actual, row))
    return result


def _tracking(item, views, field, threshold, identifier):
    rows = _delivery_rows(item["deliveries"], views, {"batting_side", "legal_after", field})
    grouped = defaultdict(list)
    for side, event, row in rows:
        movement = abs(_number(row[field], 0, 20, field))
        if identifier == "16" and event["legal_after"] > 36:
            raise ValueError("Early-swing evidence must be in the powerplay")
        if movement >= threshold:
            grouped[(side, event["bowler"])].append(event)
    return [_label(identifier, item, players=[bowler], batting_side=side, bowling_side=_other(side),
                   qualifying_deliveries=len(events), measurement=field, threshold=threshold)
            for (side, bowler), events in grouped.items() if len(events) >= 3]


def _dominates(match, side):
    if match["winner"] != side:
        return False
    first, second = match["views"]["A"], match["views"]["B"]
    return (abs(first["runs"] - second["runs"]) >= 30
            or side == "A" and second["wickets"] >= 9
            or side == "B" and second["wickets"] <= 3)


def evaluate_additional(record, teams, views, match, evidence):
    """Return extra labels, unavailable inputs and explicit recalculations."""
    if evidence is None:
        evidence = {}
    if not isinstance(evidence, dict) or set(evidence) - set(EVIDENCE_FIELDS):
        raise ValueError("Scenario evidence must use supported scenario IDs")
    supplied, unavailable = {}, []
    for identifier, fields in EVIDENCE_FIELDS.items():
        item = evidence.get(identifier)
        if item is None:
            unavailable.append({"scenario_id": identifier, "missing_fields": ["source", *fields]})
            continue
        required = {"source", *fields}
        if not isinstance(item, dict) or set(item) - required:
            raise ValueError("Unexpected scenario evidence fields for " + identifier)
        missing = sorted(required - set(item))
        if missing:
            unavailable.append({"scenario_id": identifier, "missing_fields": missing})
            continue
        if not isinstance(item["source"], str) or not item["source"].strip() or len(item["source"]) > 1000:
            raise ValueError("Scenario evidence source required")
        supplied[identifier] = item
    labels, recalculations = [], {}

    if "08" in supplied:
        item = supplied["08"]
        side = _side(item["side"])
        pid = item["player_id"]
        if _player_side(pid, teams) != side:
            raise ValueError("Promoted player must belong to supplied side")
        expected = _integer(item["expected_position"], 2, 11, "expected batting position")
        actual = teams[side].index(pid) + 1
        if actual < expected:
            labels.append(_label("08", item, players=[pid], batting_side=side, bowling_side=_other(side),
                                 expected_position=expected, actual_position=actual))

    if "13" in supplied:
        item = supplied["13"]
        hands = _hands(item["batting_hands"], teams)
        for side in ("A", "B"):
            for pair, row in _partnerships(views[side]).items():
                if row["balls"] >= 24 and row["runs"] >= 50 and all(pid in hands for pid in pair) and len({hands[pid] for pid in pair}) == 2:
                    labels.append(_label("13", item, players=pair, batting_side=side, bowling_side=_other(side),
                                         partnership_runs=row["runs"], partnership_balls=row["balls"]))

    if "14" in supplied:
        item = supplied["14"]
        stars = item["star_player_ids"]
        if not isinstance(stars, list) or not stars or len(stars) != len(set(stars)) or set(stars) - _players(teams):
            raise ValueError("Distinct known star-player IDs required")
        for pid in stars:
            side = _player_side(pid, teams)
            view = views[side]
            if not _batting(view, pid)["out"] or _batting(view, pid)["runs"] > 9:
                continue
            order = view["batting_order"]
            position = order.index(pid)
            alternatives = [p for p in order[position + 1:position + 3] if _batting(view, p)["balls"] > 0]
            bowlers = [event["bowler"] for event in _events(view) if event["batter"] == pid and _credited(event)]
            labels.append(_label("14", item, players=alternatives + bowlers, batting_side=side,
                                 bowling_side=_other(side), failed_star_id=pid, runs=_batting(view, pid)["runs"]))

    for identifier, field, threshold in (("16", "swing_degrees", 1.0), ("17", "seam_degrees", .75)):
        if identifier in supplied:
            labels.extend(_tracking(supplied[identifier], views, field, threshold, identifier))

    for identifier in ("19", "20", "21"):
        if identifier not in supplied:
            continue
        item = supplied[identifier]
        styles = _styles(item["bowling_styles"], teams)
        hands = _hands(item["batting_hands"], teams) if identifier == "21" else {}
        favorable = item.get("favorable_batter_hands", {})
        if identifier == "21" and (not isinstance(favorable, dict) or set(favorable) - set(styles)
                                  or any(value not in (["L"], ["R"]) for value in favorable.values())):
            raise ValueError("Explicit favorable batter hands required for left-arm spin")
        for side in ("A", "B"):
            view = views[side]
            for bowler in {event["bowler"] for event in _events(view)}:
                style = styles.get(bowler)
                events = _events(view, 36, 90) if identifier == "19" else _events(view)
                selected = [event for event in events if event["bowler"] == bowler]
                if identifier == "19":
                    wickets = sum(_credited(event) for event in selected)
                    runs = sum(event["runs_after"] - event["runs_before"] for event in selected)
                    matched = style in SPIN and (wickets >= 2 or len(selected) >= 30 and runs <= 42)
                    detail = {"middle_over_spin_deliveries": len(selected), "middle_over_runs": runs,
                              "middle_over_wickets": wickets}
                elif identifier == "20":
                    wickets = sum(_credited(event) for event in selected)
                    matched = style in WRIST_SPIN and wickets >= 1
                    detail = {"wrist_spin_wickets": wickets}
                else:
                    matchup_events = [event for event in selected if event["batter"] in hands]
                    matched = style in LEFT_ARM_SPIN and bowler in favorable and any(
                        _credited(event) and hands[event["batter"]] in favorable[bowler] for event in matchup_events)
                    detail = {"favorable_matchup_dismissals": sum(
                        _credited(event) and hands[event["batter"]] in favorable.get(bowler, []) for event in matchup_events)}
                if matched:
                    labels.append(_label(identifier, item, players=[bowler], batting_side=side,
                                         bowling_side=_other(side), bowling_style=style, **detail))

    if "25" in supplied:
        item = supplied["25"]
        expected = item["expected_max_overs"]
        if not isinstance(expected, dict) or not expected or set(expected) - _players(teams):
            raise ValueError("Expected part-time bowling workloads required")
        for pid, overs in expected.items():
            maximum = _number(overs, 0, 4, "expected maximum overs")
            actual = _bowling(views, pid, teams)["legal_balls"]
            if maximum <= 1 and actual >= 12 and actual > maximum * 6:
                side = _player_side(pid, teams)
                labels.append(_label("25", item, players=[pid], batting_side=_other(side), bowling_side=side,
                                     expected_max_overs=maximum, actual_deliveries=actual))

    if "26" in supplied:
        item = supplied["26"]
        primary = item["primary_bowler_ids"]
        if not isinstance(primary, list) or not primary or len(primary) != len(set(primary)) or set(primary) - _players(teams):
            raise ValueError("Distinct known primary-bowler IDs required")
        for pid in primary:
            row = _bowling(views, pid, teams)
            if row["legal_balls"] >= 24 and row["wickets"] == 0 and row["conceded"] >= 40:
                side = _player_side(pid, teams)
                alternatives = [p for p in teams[side] if p != pid and _bowling(views, p, teams)["wickets"] > 0]
                labels.append(_label("26", item, players=alternatives, batting_side=_other(side), bowling_side=side,
                                     expensive_wicketless_bowler=pid, conceded=row["conceded"]))

    if "38" in supplied:
        item = supplied["38"]
        side = _side(item["underdog_side"])
        if _dominates(match, side):
            batting = [pid for pid, row in views[side]["players"].items() if pid in teams[side] and row["runs"] >= 20]
            bowling = [pid for pid, row in views[_other(side)]["players"].items() if pid in teams[side] and row["wickets"] > 0]
            labels.append(_label("38", item, players=batting + bowling, batting_side=side,
                                 bowling_side=_other(side), winner=match["winner"], underdog_side=side))

    if "41" in supplied:
        item = supplied["41"]
        if type(item["heavy_dew"]) is not bool:
            raise ValueError("Heavy-dew observation must be boolean")
        if item["heavy_dew"]:
            labels.append(_label("41", item, adjustment="REASSESS_SECOND_INNINGS_BOWLING_EFFECTIVENESS",
                                 probability_change="NOT_APPLIED_WITHOUT_VALIDATED_DEW_MODEL"))

    if "42" in supplied:
        item = supplied["42"]
        if item["pitch_condition"] != "DRY_DETERIORATING":
            raise ValueError("Unsupported pitch-condition evidence")
        labels.append(_label("42", item, adjustment="INCREASE_RELEVANT_SPIN_SCENARIO_REVIEW",
                             probability_change="NOT_APPLIED_WITHOUT_VALIDATED_PITCH_MODEL"))

    if "43" in supplied:
        item = supplied["43"]
        overs = _integer(item["effective_overs"], 1, 19, "rain-shortened overs")
        if item["reason"] != "RAIN":
            raise ValueError("Rain-shortened scenario requires rain evidence")
        for side in ("A", "B"):
            if record["innings"][0 if side == "A" else 1].get("conditions", {}).get("overs_effective") != overs:
                raise ValueError("Rain-shortened evidence contradicts ledger overs")
        labels.append(_label("43", item, effective_overs=overs, adjustment="PRIORITISE_IMMEDIATE_OPPORTUNITIES"))

    if "44" in supplied:
        item = supplied["44"]
        overs = _integer(item["effective_overs"], 1, 20, "DLS effective overs")
        original = _integer(item["original_target"], 1, 2001, "original target")
        revised = _integer(item["revised_target"], 1, 2001, "revised target")
        resources = _number(item["resources_available"], 0, 1, "DLS resources")
        if item["method"] != "DLS" or record["innings"][1].get("target") != revised:
            raise ValueError("DLS evidence must match the actual revised chase target")
        for innings in record["innings"]:
            if innings.get("conditions", {}).get("overs_effective") != overs:
                raise ValueError("DLS evidence contradicts ledger overs")
        chase = views["B"]
        remaining = max(0, revised - chase["runs"])
        balls_left = max(0, overs * 6 - chase["legal_balls"])
        recalculation = {"original_target": original, "revised_target": revised,
                         "effective_overs": overs, "resources_available": resources,
                         "runs_still_required": remaining, "balls_remaining": balls_left,
                         "required_runs_per_ball": remaining / balls_left if balls_left else None,
                         "dls_table_fitted": False}
        recalculations["44"] = recalculation
        labels.append(_label("44", item, batting_side="B", bowling_side="A", **recalculation))

    if "45" in supplied:
        item = supplied["45"]
        dimensions = item["boundary_dimensions"]
        if not isinstance(dimensions, dict) or set(dimensions) != {"leg_side_m", "off_side_m"}:
            raise ValueError("Exact leg/off boundary dimensions required")
        leg = _number(dimensions["leg_side_m"], 40, 100, "leg-side boundary")
        off = _number(dimensions["off_side_m"], 40, 100, "off-side boundary")
        rows = _delivery_rows(item["deliveries"], views, {"batting_side", "legal_after", "direction", "boundary_runs"})
        short = "LEG" if leg < off else "OFF"
        grouped = defaultdict(list)
        for side, event, row in rows:
            if row["direction"] not in ("LEG", "OFF") or row["boundary_runs"] not in (4, 6):
                raise ValueError("Invalid directional boundary evidence")
            if event["outcome"] not in ("4", "6") or int(event["outcome"]) != row["boundary_runs"]:
                raise ValueError("Directional boundary contradicts delivery runs")
            if row["direction"] == short:
                grouped[(side, event["batter"])].append(event)
        if abs(leg - off) >= 5:
            for (side, batter), events in grouped.items():
                if len(events) >= 3:
                    labels.append(_label("45", item, players=[batter], batting_side=side, bowling_side=_other(side),
                                         short_side=short, leg_side_m=leg, off_side_m=off,
                                         short_side_boundaries=len(events)))

    if "46" in supplied:
        item = supplied["46"]
        side = _side(item["side"])
        pid, replaced = item["player_id"], item["replaced_player_id"]
        if _player_side(pid, teams) != side or _player_side(replaced, teams) != side or pid == replaced:
            raise ValueError("Impact player and replaced player must be distinct teammates")
        if item["expected_participant"] is not False or item["actual_role"] not in ("BAT", "BOWL", "AR"):
            raise ValueError("Unexpected impact-player evidence required")
        batting = _batting(views[side], pid)["balls"]
        bowling = _bowling(views, pid, teams)["legal_balls"]
        role = item["actual_role"]
        participated = batting > 0 and role in ("BAT", "AR") or bowling > 0 and role in ("BOWL", "AR")
        if participated:
            labels.append(_label("46", item, players=[pid], batting_side=side, bowling_side=_other(side),
                                 replaced_player_id=replaced, actual_role=role,
                                 batting_deliveries=batting, bowling_deliveries=bowling,
                                 role_recalculated=True))

    if "47" in supplied:
        item = supplied["47"]
        if not isinstance(item["reductions"], list) or not item["reductions"]:
            raise ValueError("Nonempty workload-reduction evidence required")
        for reduction in item["reductions"]:
            required = {"player_id", "kind", "expected_balls", "actual_balls", "unit"}
            if not isinstance(reduction, dict) or set(reduction) != required:
                raise ValueError("Exact workload-reduction evidence required")
            pid = reduction["player_id"]
            side = _player_side(pid, teams)
            expected = _integer(reduction["expected_balls"], 1, 120, "expected workload")
            actual = _integer(reduction["actual_balls"], 0, 120, "actual workload")
            unit = reduction["unit"]
            if reduction["kind"] not in ("INJURY", "REDUCED_WORKLOAD") or unit not in ("BATTING_DELIVERIES", "BOWLING_DELIVERIES"):
                raise ValueError("Invalid workload-reduction type")
            observed = (_batting(views[side], pid)["balls"] if unit == "BATTING_DELIVERIES"
                        else _bowling(views, pid, teams)["legal_balls"])
            if observed != actual:
                raise ValueError("Workload evidence contradicts the delivery ledger")
            if actual < expected:
                alternatives = ([p for p in teams[side] if p != pid and _batting(views[side], p)["balls"] > 0]
                                if unit == "BATTING_DELIVERIES" else
                                [p for p in teams[side] if p != pid and _bowling(views, p, teams)["legal_balls"] > 0])
                labels.append(_label("47", item, players=alternatives, batting_side=side, bowling_side=_other(side),
                                     reduced_player_id=pid, kind=reduction["kind"], unit=unit,
                                     expected_balls=expected, actual_balls=actual,
                                     redistribution_opportunity=expected - actual))

    if "48" in supplied:
        item = supplied["48"]
        if not isinstance(item["caught_behind"], list):
            raise ValueError("Caught-behind evidence must be a list")
        keepers = item["wicketkeepers"]
        if not isinstance(keepers, dict) or not keepers or any(_player_side(pid, teams) != _side(side) for side, pid in keepers.items()):
            raise ValueError("Wicketkeeper identities must match their sides")
        rows = _delivery_rows(item["caught_behind"], views,
                              {"batting_side", "legal_after", "fielder_id", "bowler_id"})
        grouped = defaultdict(list)
        for side, event, row in rows:
            keeper = keepers.get(_other(side))
            if (event.get("dismissal_kind") != "caught" or event.get("fielding_attribution") != row["fielder_id"]
                    or event["bowler"] != row["bowler_id"] or row["fielder_id"] != keeper):
                raise ValueError("Caught-behind evidence contradicts the dismissal ledger")
            grouped[(side, keeper)].append(event)
        for (side, keeper), events in grouped.items():
            if len(events) >= 2:
                labels.append(_label("48", item, players=[keeper] + [event["bowler"] for event in events],
                                     batting_side=side, bowling_side=_other(side), caught_behind_count=len(events)))

    if "50" in supplied:
        item = supplied["50"]
        expected = item["expected"]
        if not isinstance(expected, dict) or not expected:
            raise ValueError("Expected bowling allocation required")
        for side, plan in expected.items():
            _side(side)
            if not isinstance(plan, dict) or not plan or set(plan) - {"opening_bowler_ids", "death_bowler_ids"}:
                raise ValueError("Exact expected opening/death bowling allocation required")
            view = views[_other(side)]
            events = _events(view)
            actual_opening = [events[0]["bowler"]] if events else []
            actual_death = sorted({event["bowler"] for event in _events(view, 96, 120)})
            changed = set()
            for phase, actual in (("opening_bowler_ids", actual_opening), ("death_bowler_ids", actual_death)):
                if phase not in plan:
                    continue
                wanted = plan[phase]
                if (not isinstance(wanted, list) or not wanted or len(wanted) != len(set(wanted))
                        or any(_player_side(pid, teams) != side for pid in wanted)):
                    raise ValueError("Expected bowlers must belong to the supplied side")
                if actual and actual != wanted:
                    changed.update(actual)
            if changed:
                allocations = {name: {pid: sum(event["bowler"] == pid for event in _events(view, start, end))
                                      for pid in teams[side] if any(event["bowler"] == pid for event in _events(view, start, end))}
                               for name, start, end in (("powerplay", 0, 36), ("middle", 36, 90), ("death", 90, 120))}
                labels.append(_label("50", item, players=changed, batting_side=_other(side), bowling_side=side,
                                     expected=plan, actual_opening_bowler_ids=actual_opening,
                                     actual_death_bowler_ids=actual_death, actual_phase_deliveries=allocations))

    return {"labels": labels, "unavailable_scenarios": unavailable, "recalculations": recalculations}
