"""Complete delivery-event ledger and fantasy-relevant cricket accounting."""
from .official_scoring import score_official, RULE_VERSION
from .intelligence.event_model import DISMISSALS


def empty_player():
    return {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False,
            "wickets": 0, "legal_balls": 0, "conceded": 0, "dots": 0, "maidens": 0,
            "bowled_lbw": 0, "catches": 0, "stumpings": 0, "run_outs": 0}


def apply_event(scorecard, event, *, batter, bowler, batting_order, batting_team, bowling_team):
    """Apply one observed/simulated complete event to a mutable innings ledger."""
    if not event.get("supported"):
        raise ValueError("Unsupported compound event")
    if not batting_order:
        raise ValueError("Innings has no available batting order")
    if batter not in batting_order:
        # Cricsheet contains substitutions and batting-order entries not present
        # in the XI list. Keep the observed identity; do not invent an order.
        batting_order.append(batter)
    striker_index = batting_order.index(batter)
    if len(batting_order) < 2:
        raise ValueError("Innings has no non-striker")
    batting = scorecard.setdefault(batter, empty_player())
    bowling = scorecard.setdefault(bowler, empty_player())
    if event["legal"]:
        batting["balls"] += 1
        bowling["legal_balls"] += 1
    runs = event["batter_runs"]
    batting["runs"] += runs
    if runs == 4:
        batting["fours"] += 1
    elif runs == 6:
        batting["sixes"] += 1
    bowling["conceded"] += event["total"]
    if event["total"] == 0:
        bowling["dots"] += 1
    for dismissal in event["dismissals"]:
        out = scorecard.setdefault(dismissal["player_out"], empty_player())
        out["out"] = True
        kind = dismissal["kind"]
        if kind in ("bowled", "lbw"):
            bowling["bowled_lbw"] += 1
        if kind != "run out":
            bowling["wickets"] += 1
        if kind == "stumped":
            for fielder in dismissal["fielders"]:
                f = scorecard.setdefault(fielder["id"], empty_player())
                f["stumpings"] += 1
        elif kind in ("caught", "caught and bowled"):
            for fielder in dismissal["fielders"]:
                f = scorecard.setdefault(fielder["id"], empty_player())
                f["catches"] += 1
        elif kind == "run out":
            for fielder in dismissal["fielders"]:
                f = scorecard.setdefault(fielder["id"], empty_player())
                f["run_outs"] += 1
        if dismissal["player_out"] in batting_order:
            batting_order.remove(dismissal["player_out"])
    if event["legal"] and runs % 2 and striker_index < 2 and len(batting_order) > 1:
        other = 1 - striker_index
        batting_order[striker_index], batting_order[other] = batting_order[other], batting_order[striker_index]
    return scorecard


def scorecard_fantasy(scorecard, *, is_playing=True, roles=None):
    result = {}
    for player, stats in scorecard.items():
        result[player] = score_official(match_format="T20", runs=stats.get("runs", 0),
            fours=stats.get("fours", 0), sixes=stats.get("sixes", 0), balls_faced=stats.get("balls", 0),
            wickets=stats.get("wickets", 0), overs_bowled=stats.get("legal_balls", 0) // 6 + (stats.get("legal_balls", 0) % 6) / 10,
            runs_conceded=stats.get("conceded", 0), dots=stats.get("dots", 0), maidens=stats.get("maidens", 0),
            bowled_lbw=stats.get("bowled_lbw", 0), catches=stats.get("catches", 0),
            stumpings=stats.get("stumpings", 0), run_outs_direct=stats.get("run_outs", 0),
            was_dismissed=stats.get("out", False), is_playing=is_playing,
            role=(roles or {}).get(player, "BAT"))["total_points"]
    return {"rule_version": RULE_VERSION, "player_points": result}
