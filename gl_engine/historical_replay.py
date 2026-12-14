"""Deterministic full-match replay from observed deliveries."""
from collections import defaultdict

from .complete_events import apply_event, empty_player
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
        order = list(info.get("players", {}).get(innings["team"], []))
        for over in innings.get("overs", []):
            for row in over.get("deliveries", []):
                event = extract_event(row, registry)
                if not event["supported"]:
                    unsupported.append(event.get("reason"))
                    continue
                directness = {f["id"]: "indirect" for dismissal in event["dismissals"] for f in dismissal["fielders"]}
                apply_event(card, event, batter=registry[row["batter"]], bowler=registry[row["bowler"]],
                            batting_order=order, batting_team=innings["team"], bowling_team="opposition",
                            run_out_directness=directness if event["dismissals"] else None)
        runs = sum(row["runs"]["total"] for over in innings["overs"] for row in over["deliveries"])
        wickets = sum(len(row.get("wickets", [])) for over in innings["overs"] for row in over["deliveries"])
        legal = sum(not (row.get("extras", {}).get("wides") or row.get("extras", {}).get("noballs"))
                    for over in innings["overs"] for row in over["deliveries"])
        innings_results.append({"team": innings["team"], "runs": runs, "wickets": wickets, "legal_balls": legal})
    fantasy = None
    if participation is not None and roles is not None:
        fmt = score_format(rules)
        fantasy = {}
        for pid, stats in card.items():
            fantasy[pid] = score_official(match_format=fmt, runs=stats["runs"], fours=stats["fours"], sixes=stats["sixes"],
                balls_faced=stats["balls"], wickets=stats["wickets"], overs_bowled=stats["legal_balls"] // 6 + stats["legal_balls"] % 6 / 10,
                runs_conceded=stats["conceded"], dots=stats["dots"], maidens=stats["maidens"], bowled_lbw=0,
                catches=stats["catches"], stumpings=stats["stumpings"], run_outs_direct=stats["run_outs_direct"],
                run_outs_indirect=stats["run_outs_indirect"], was_dismissed=stats["out"], is_playing=True,
                role=roles.get(pid, "BAT"))["total_points"] if participation.get(pid, False) else None
    return {"format": rules.match_format, "balls_per_set": rules.balls_per_set, "innings": innings_results,
            "players": dict(card), "fantasy_points": fantasy, "unsupported_events": unsupported,
            "outcome": info.get("outcome"), "toss": info.get("toss")}
