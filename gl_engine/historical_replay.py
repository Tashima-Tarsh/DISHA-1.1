"""Deterministic full-match replay from observed deliveries.

Independently implements the legal-ball accounting and opt-in fact-recording
patterns reviewed in SimCricketX engine/cricket_math.py and CricVerse
engine/ball_record.py. Records describe observations, not predictions.
"""
from copy import deepcopy
from collections import defaultdict

from .complete_events import apply_event, empty_player, scorecard_fantasy
from .format_rules import replay_rules, score_format, validate_historical_structure
from .intelligence.event_model import extract_event
from .official_scoring import score_official


def replay_match(document, *, participation=None, roles=None, include_delivery_facts=False):
    info = document["info"]
    rules = replay_rules(info)
    validate_historical_structure(document, rules)
    registry = info.get("registry", {}).get("people", {})
    card = defaultdict(empty_player)
    unsupported = []
    innings_results = []
    facts = [] if include_delivery_facts else None
    for index, innings in enumerate(document.get("innings", []), 1):
        if innings.get("super_over"):
            continue
        order = list(info.get("players", {}).get(innings["team"], []))
        free_hit = False
        innings_legal = 0
        innings_runs = 0
        for over in innings.get("overs", []):
            free_hit = False
            over_bowlers = set()
            over_legal = 0
            over_supported = True
            for sequence, row in enumerate(over.get("deliveries", []), 1):
                bowler = registry[row["bowler"]]
                over_bowlers.add(bowler)

                event = extract_event(row, registry)
                if not event["supported"]:
                    over_supported = False
                    unsupported.append(event.get("reason"))
                else:
                    directness = {f["id"]: "indirect" for dismissal in event["dismissals"] for f in dismissal["fielders"]}
                    apply_event(card, event, batter=registry[row["batter"]], bowler=registry[row["bowler"]],
                                batting_order=order, batting_team=innings["team"], bowling_team="opposition",
                                free_hit_before=free_hit,
                                run_out_directness=directness if event["dismissals"] else None)
                extras = row.get("extras", {})
                is_legal = not (extras.get("wides") or extras.get("noballs"))
                if facts is not None:
                    facts.append({"innings": index, "team": innings["team"],
                                  "source_over": over["over"], "source_sequence": sequence,
                                  "legal_balls_before": innings_legal,
                                  "legal_balls_after": innings_legal + int(is_legal),
                                  "delivery_runs_before": innings_runs,
                                  "delivery_runs_after": innings_runs + row["runs"]["total"],
                                  "batter_id": registry[row["batter"]], "bowler_id": bowler,
                                  "non_striker_id": registry.get(row.get("non_striker")),
                                  "legal": is_legal, "runs": deepcopy(row["runs"]),
                                  "extras": deepcopy(extras), "wickets": deepcopy(row.get("wickets", [])),
                                  "supported": event["supported"],
                                  "unsupported_reason": event.get("reason")})
                over_legal += int(is_legal)
                innings_legal += int(is_legal)
                innings_runs += row["runs"]["total"]
                free_hit = ("noballs" in extras or (free_hit and "wides" in extras)) if rules.match_format in ("T20", "T10", "HUNDRED") else False
            if (over_supported and over_legal == rules.balls_per_set and len(over_bowlers) == 1 and sum(row["runs"]["total"] - row.get("extras", {}).get("byes", 0) - row.get("extras", {}).get("legbyes", 0) - row.get("extras", {}).get("penalty", 0)
                                              for row in over["deliveries"]) == 0):
                card.setdefault(bowler, empty_player())["maidens"] += 1
        runs = sum(row["runs"]["total"] for over in innings["overs"] for row in over["deliveries"])
        wickets = sum(wicket.get("kind") not in ("retired hurt", "retired not out") for over in innings["overs"] for row in over["deliveries"] for wicket in row.get("wickets", []))
        legal = sum(not (row.get("extras", {}).get("wides") or row.get("extras", {}).get("noballs"))
                    for over in innings["overs"] for row in over["deliveries"])
        innings_results.append({"team": innings["team"], "runs": runs, "wickets": wickets, "legal_balls": legal})
    fantasy = None
    fantasy_status = "NOT_REQUESTED"
    if participation is not None and roles is not None:
        if unsupported:
            fantasy_status = "INSUFFICIENT_EVENT_EVIDENCE"
        elif rules.scoring_format not in ("T20", "ODI"):
            fantasy_status = "UNVERIFIED_FORMAT_PROFILE"
        else:
            fantasy = scorecard_fantasy(card, participation=participation, roles=roles, match_format=score_format(rules))["player_points"]
            fantasy_status = "RECONSTRUCTED_CURRENT_PROFILE_NOT_PLATFORM_GROUND_TRUTH"

    result = {"format": rules.match_format, "balls_per_set": rules.balls_per_set, "innings": innings_results,
            "players": dict(card), "fantasy_points": fantasy, "fantasy_scoring_status": fantasy_status, "unsupported_events": unsupported,
            "outcome": info.get("outcome"), "toss": info.get("toss")}
    if facts is not None:
        result["delivery_facts"] = facts
        result["delivery_facts_scope"] = "REGULAR_INNINGS_OBSERVED_DELIVERIES_ONLY"
    return result
