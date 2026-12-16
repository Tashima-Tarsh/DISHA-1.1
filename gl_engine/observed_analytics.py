"""Observed, cutoff-safe cricket aggregates and comparable chase states.

Inputs are Cricsheet-shaped scorecards. Results are descriptive historical
research evidence, never calibrated probabilities or physical pitch evidence.
"""
from collections import Counter, defaultdict
from datetime import date
import hashlib
import json

from .intelligence.delivery import CREDITED


LIMITED_OVERS = {"T20": 20, "ODI": 50, "T10": 10}
NOT_OUT = {"retired hurt", "retired not out"}


def _cutoff(before):
    if not isinstance(before, str):
        raise ValueError("Explicit ISO cutoff required")
    parsed = date.fromisoformat(before)
    if parsed.isoformat() != before:
        raise ValueError("Explicit ISO cutoff required")
    return parsed


def _id(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 180 or any(ord(c) < 32 for c in value):
        raise ValueError("Source identity must be nonempty text")
    return value


def _match_date(info):
    dates = info.get("dates")
    if not isinstance(dates, list) or not dates:
        raise ValueError("Match date required")
    return max(_cutoff(value) for value in dates)


def _scope(document, *, before, gender=None, match_format=None, competition=None):
    info = document.get("info", {})
    if _match_date(info) >= _cutoff(before):
        return None
    if gender is not None and info.get("gender") != gender:
        return None
    if match_format is not None and info.get("match_type") != match_format:
        return None
    if competition is not None and info.get("event", {}).get("name") != competition:
        return None
    return info


def _registry(info):
    people = info.get("registry", {}).get("people", {})
    if not isinstance(people, dict) or not people:
        raise ValueError("Canonical Cricsheet registry required")
    return {_id(name): _id(identifier) for name, identifier in people.items()}


def _runs(row):
    runs = row.get("runs", {})
    batter, extras, total = (runs.get(key) for key in ("batter", "extras", "total"))
    if any(type(value) is not int or value < 0 for value in (batter, extras, total)):
        raise ValueError("Delivery runs must be nonnegative integers")
    detail = row.get("extras", {})
    if any(type(value) is not int or value < 0 for value in detail.values()):
        raise ValueError("Extras must be nonnegative integers")
    if batter + extras != total or sum(detail.values()) != extras:
        raise ValueError("Delivery runs do not reconcile")
    return batter, detail, total


def _regular_innings(document):
    innings = [row for row in document.get("innings", []) if not row.get("super_over")]
    if not innings:
        raise ValueError("Regular innings required")
    return innings


def observed_player_statistics(documents, *, before, gender=None, match_format=None, competition=None):
    """Aggregate only scorecards available strictly before the entire cutoff date."""
    if isinstance(documents, dict):
        documents = documents.items()
    players = defaultdict(lambda: {"batting": Counter(), "bowling": Counter(), "fielding": Counter(),
                                   "dismissal_types": Counter(), "matches": set(), "last_date": None})
    matches = 0
    seen = set()
    for supplied_id, document in documents:
        match_id = _id(supplied_id)
        if match_id in seen:
            raise ValueError("Duplicate match identity")
        seen.add(match_id)
        info = _scope(document, before=before, gender=gender, match_format=match_format, competition=competition)
        if info is None:
            continue
        registry = _registry(info)
        match_day = max(info["dates"])
        for innings in _regular_innings(document):
            for over in innings.get("overs", []):
                for row in over.get("deliveries", []):
                    batter_runs, extras, total = _runs(row)
                    batter_name, bowler_name = _id(row.get("batter")), _id(row.get("bowler"))
                    try:
                        batter, bowler = registry[batter_name], registry[bowler_name]
                    except KeyError as exc:
                        raise ValueError("Delivery participant lacks canonical identity") from exc
                    legal = not (extras.get("wides") or extras.get("noballs"))
                    faced = not extras.get("wides")
                    bat = players[batter]["batting"]
                    bat["deliveries"] += 1
                    bat["balls_faced"] += faced
                    bat["runs"] += batter_runs
                    bat["dots"] += batter_runs == 0 and not extras and faced
                    bat["fours"] += batter_runs == 4 and not row["runs"].get("non_boundary", False)
                    bat["sixes"] += batter_runs == 6 and not row["runs"].get("non_boundary", False)
                    bowl = players[bowler]["bowling"]
                    bowl["deliveries"] += 1
                    bowl["legal_balls"] += legal
                    bowl["conceded"] += total - sum(extras.get(key, 0) for key in ("byes", "legbyes", "penalty"))
                    for wicket in row.get("wickets", []):
                        kind, dismissed_name = wicket.get("kind"), _id(wicket.get("player_out"))
                        if dismissed_name not in registry:
                            raise ValueError("Dismissed player lacks canonical identity")
                        if dismissed_name == batter_name:
                            if kind not in NOT_OUT:
                                bat["dismissals"] += 1
                                players[batter]["dismissal_types"][kind] += 1
                        if kind in CREDITED:
                            bowl["wickets"] += 1
                        for fielder in wicket.get("fielders", []):
                            fielder_name = _id(fielder.get("name"))
                            if fielder_name not in registry:
                                raise ValueError("Fielder lacks canonical identity")
                            stats = players[registry[fielder_name]]["fielding"]
                            stats["catches"] += kind in ("caught", "caught and bowled")
                            stats["stumpings"] += kind == "stumped"
                            stats["run_outs"] += kind == "run out"
                        if kind == "caught and bowled" and not wicket.get("fielders"):
                            players[bowler]["fielding"]["catches"] += 1
                    for identifier in (batter, bowler):
                        players[identifier]["matches"].add(match_id)
                        players[identifier]["last_date"] = max(players[identifier]["last_date"] or match_day, match_day)
        matches += 1
    result = {}
    for identifier, stats in sorted(players.items()):
        batting, bowling = stats["batting"], stats["bowling"]
        result[identifier] = {
            "matches_observed": len(stats["matches"]), "last_observed_date": stats["last_date"],
            "batting": {**dict(batting),
                        "strike_rate": batting["runs"] / batting["balls_faced"] * 100 if batting["balls_faced"] else None,
                        "average": batting["runs"] / batting["dismissals"] if batting["dismissals"] else None},
            "bowling": {**dict(bowling),
                        "economy": bowling["conceded"] / bowling["legal_balls"] * 6 if bowling["legal_balls"] else None},
            "fielding": dict(stats["fielding"]), "dismissal_types": dict(stats["dismissal_types"]),
        }
    return {"status": "OBSERVED_HISTORICAL_RESEARCH", "before": before, "matches": matches,
            "players": result, "calibrated_forecast": False,
            "attribution": "Cricsheet / Stephen Rushe; ODC-BY-1.0"}


def _validate_query_states(states):
    if not isinstance(states, list):
        raise ValueError("Observed chase states must be supplied as a list")
    for row in states:
        if not isinstance(row, dict):
            raise ValueError("Invalid chase state")
        for key in ("runs_needed", "balls_remaining", "wickets_in_hand"):
            if type(row.get(key)) is not int or row[key] < 0:
                raise ValueError("Invalid chase state")
        if not isinstance(row.get("match_id"), str) or not row["match_id"] or not isinstance(row.get("evidence_ref"), str) or not row["evidence_ref"]:
            raise ValueError("Chase evidence identity required")
        if not isinstance(row.get("date"), str):
            raise ValueError("Chase date required")
        if type(row.get("won")) is not bool or not 1 <= row["wickets_in_hand"] <= 10 or row["runs_needed"] <= 0 or row["balls_remaining"] <= 0:
            raise ValueError("Invalid chase outcome or resources")
        _cutoff(row["date"])


def chase_states(documents, *, before, match_format="T20", gender=None, competition=None, include_exclusions=False):
    """Produce one state per delivery, before its outcome, for ordinary chases.

    D/L-adjusted and malformed/incomplete chases are excluded, never silently
    treated as unadjusted run-rate evidence.
    """
    if match_format not in LIMITED_OVERS:
        raise ValueError("Unsupported limited-overs format")
    if isinstance(documents, dict):
        documents = documents.items()
    states = []
    seen = set()
    exclusions = Counter()
    for supplied_id, document in documents:
        match_id = _id(supplied_id)
        if match_id in seen:
            raise ValueError("Duplicate match identity")
        seen.add(match_id)
        info = _scope(document, before=before, gender=gender, match_format=match_format, competition=competition)
        if info is None:
            continue
        _registry(info)
        innings = _regular_innings(document)
        outcome = info.get("outcome", {})
        if len(innings) != 2 or not outcome.get("winner") or outcome.get("result"):
            exclusions["INCOMPLETE_TIE_OR_NO_RESULT"] += 1
            continue
        if outcome.get("method"):
            exclusions["ADJUSTED_RESULT_METHOD_NOT_ORDINARY_CHASE"] += 1
            continue
        first, second = innings
        first_total = sum(_runs(row)[2] for over in first.get("overs", []) for row in over.get("deliveries", []))
        target_record = second.get("target") or {}
        supplied_target = target_record.get("runs")
        if supplied_target is None:
            target, target_source = first_total + 1, "OBSERVED_FIRST_INNINGS_PLUS_ONE_NOT_OFFICIAL_ADJUSTMENT"
        elif type(supplied_target) is int and supplied_target > 0:
            target, target_source = supplied_target, "SOURCE_INNINGS_TARGET"
        else:
            raise ValueError("Invalid chase target")
        overs = info.get("overs", LIMITED_OVERS[match_format])
        balls_per_over = info.get("balls_per_over", 6)
        if type(overs) is not int or overs <= 0 or type(balls_per_over) is not int or balls_per_over <= 0:
            raise ValueError("Invalid innings allocation")
        total_balls = overs * balls_per_over
        runs = legal = wickets = 0
        source = json.dumps(document, sort_keys=True, separators=(",", ":")).encode()
        match_states = []
        invalid = False
        for over in second.get("overs", []):
            for row in over.get("deliveries", []):
                _runs(row)
                if legal >= total_balls or runs >= target or wickets >= 10:
                    exclusions["DELIVERY_AFTER_ORDINARY_TERMINATION"] += 1
                    invalid = True
                    break
                match_states.append({"match_id": match_id, "date": max(info["dates"]),
                               "batting_team": second["team"], "opposition": first["team"],
                               "target": target, "target_source": target_source,
                               "runs_needed": target - runs, "balls_remaining": total_balls - legal,
                               "wickets_in_hand": 10 - wickets,
                               "innings_runs": runs, "innings_legal_balls": legal, "innings_wickets": wickets,
                               "winner": info.get("outcome", {}).get("winner"),
                               "won": info.get("outcome", {}).get("winner") == second["team"],
                               "evidence_ref": f"{match_id}:2:{over['over']}:{legal}",
                               "source_sha256": hashlib.sha256(source).hexdigest()})
                _, extras, delivery_runs = _runs(row)
                runs += delivery_runs
                legal += not (extras.get("wides") or extras.get("noballs"))
                wickets += sum(wicket.get("kind") not in NOT_OUT for wicket in row.get("wickets", []))
            if invalid:
                break
        if not invalid:
            if runs < target and wickets < 10 and legal < total_balls:
                exclusions["INCOMPLETE_CHASE"] += 1
            else:
                states.extend(match_states)
    states.sort(key=lambda row: (row["date"], row["match_id"], row["innings_legal_balls"], row["evidence_ref"]))
    if include_exclusions:
        return {"states": states, "exclusions": dict(exclusions), "ordinary_chases_only": True}
    return states


def _tolerance(value):
    if type(value) is not int or not 0 <= value <= 600:
        raise ValueError("Tolerances must be bounded nonnegative integers")
    return value


def similar_chases(states, *, runs_needed, balls_remaining, wickets_in_hand,
                   runs_tolerance=10, balls_tolerance=6, wickets_tolerance=1, limit=100, before=None):
    """Return comparable observed states without a calibrated forecast.

    Within-match states are dependent, so no independent-sample confidence
    interval is claimed.
    """
    for value in (runs_needed, balls_remaining):
        if type(value) is not int or not 1 <= value <= 10000:
            raise ValueError("Chase resources must be positive and bounded")
    if type(wickets_in_hand) is not int or not 1 <= wickets_in_hand <= 10:
        raise ValueError("Wickets in hand must be between one and ten")
    for value in (runs_tolerance, balls_tolerance, wickets_tolerance):
        _tolerance(value)
    if type(limit) is not int or not 1 <= limit <= 1000:
        raise ValueError("Limit must be between 1 and 1000")
    _validate_query_states(states)
    if before is not None:
        _cutoff(before)
        states = [row for row in states if row["date"] < before]
    selected = [row for row in states if abs(row["runs_needed"] - runs_needed) <= runs_tolerance
                and abs(row["balls_remaining"] - balls_remaining) <= balls_tolerance
                and abs(row["wickets_in_hand"] - wickets_in_hand) <= wickets_tolerance]
    selected.sort(key=lambda row: (abs(row["runs_needed"] - runs_needed) + abs(row["balls_remaining"] - balls_remaining)
                                   + abs(row["wickets_in_hand"] - wickets_in_hand), row["date"], row["match_id"], row["evidence_ref"]))
    count = len(selected)
    wins = sum(row["won"] for row in selected)
    return {"status": "OBSERVED_HISTORICAL_RESEARCH", "observations": count,
            "independent_matches": len({row["match_id"] for row in selected}), "wins": wins,
            "observed_win_rate": wins / count if count else None,
            "uncertainty": "NOT_COMPUTED_WITHIN_MATCH_STATES_ARE_DEPENDENT",
            "states": selected[:limit], "returned": min(count, limit),
            "calibrated_forecast": False, "selection_is_not_causal": True}
