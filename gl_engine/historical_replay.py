"""Deterministic full-match replay from observed deliveries."""
from collections import defaultdict

from .complete_events import apply_event, empty_player, scorecard_fantasy
from .format_rules import replay_rules, score_format, validate_historical_structure
from .intelligence.event_model import extract_event
from .official_scoring import score_official


def replay_match(document, *, participation=None, roles=None):
    info = document["info"]
    rules = replay_rules(info)
    validate_historical_structure(document, rules)
    registry = info.get("registry", {}).get("people", {})
    card = defaultdict(empty_player)
    unsupported = []
    innings_results = []
    for index, innings in enumerate(document.get("innings", []), 1):
        if innings.get("super_over"):
            continue
        order = list(info.get("players", {}).get(innings["team"], []))
        free_hit = False
        for over in innings.get("overs", []):
            over_bowlers = set()
            for row in over.get("deliveries", []):
                bowler = registry[row["bowler"]]
                over_bowlers.add(bowler)

                event = extract_event(row, registry)
                if not event["supported"]:
                    unsupported.append(event.get("reason"))
                else:
                    directness = {f["id"]: "indirect" for dismissal in event["dismissals"] for f in dismissal["fielders"]}
                    apply_event(card, event, batter=registry[row["batter"]], bowler=registry[row["bowler"]],
                                batting_order=order, batting_team=innings["team"], bowling_team="opposition",
                                free_hit_before=free_hit,
                                run_out_directness=directness if event["dismissals"] else None)
                extras = row.get("extras", {})
                free_hit = ("noballs" in extras or (free_hit and "wides" in extras)) if rules.match_format in ("T20", "T10", "HUNDRED") else False
            if len(over_bowlers) == 1 and sum(row["runs"]["total"] - row.get("extras", {}).get("byes", 0) - row.get("extras", {}).get("legbyes", 0) - row.get("extras", {}).get("penalty", 0)
                                              for row in over["deliveries"]) == 0:
                card.setdefault(bowler, empty_player())["maidens"] += 1
        runs = sum(row["runs"]["total"] for over in innings["overs"] for row in over["deliveries"])
        wickets = sum(wicket.get("kind") not in ("retired hurt", "retired out") for over in innings["overs"] for row in over["deliveries"] for wicket in row.get("wickets", []))
        legal = sum(not (row.get("extras", {}).get("wides") or row.get("extras", {}).get("noballs"))
                    for over in innings["overs"] for row in over["deliveries"])
        innings_results.append({"team": innings["team"], "runs": runs, "wickets": wickets, "legal_balls": legal})
    fantasy = None
    if participation is not None and roles is not None and not unsupported:
        fantasy = scorecard_fantasy(card, participation=participation, roles=roles, match_format=score_format(rules))["player_points"]

    return {"format": rules.match_format, "balls_per_set": rules.balls_per_set, "innings": innings_results,
            "players": dict(card), "fantasy_points": fantasy, "unsupported_events": unsupported,
            "outcome": info.get("outcome"), "toss": info.get("toss")}
