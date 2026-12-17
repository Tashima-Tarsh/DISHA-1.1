"""Complete delivery-event ledger and evidence-bounded fantasy accounting."""
from .official_scoring import score_official, RULE_VERSION
from .intelligence.delivery import CREDITED

BOWLER_DISMISSALS = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}


def empty_player():
    return {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False,
            "wickets": 0, "legal_balls": 0, "conceded": 0, "dots": 0, "maidens": 0,
            "bowled_lbw": 0, "catches": 0, "stumpings": 0, "run_outs_direct": 0, "run_outs_indirect": 0}


def apply_event(scorecard, event, *, batter, bowler, batting_order, batting_team, bowling_team,
                free_hit_before=False, run_out_directness=None):
    """Apply an observed event; unsupported state transitions fail closed."""
    if not event.get("supported"):
        raise ValueError("Unsupported compound event")
    if not batting_order:
        raise ValueError("Innings has no available batting order")
    if batter not in batting_order:
        batting_order.append(batter)
    striker_index = batting_order.index(batter)
    if len(batting_order) < 2:
        raise ValueError("Innings has no non-striker")
    if free_hit_before and any(d["kind"] in BOWLER_DISMISSALS for d in event["dismissals"]):
        raise ValueError("Bowler-credited dismissal on a free hit")
    batting = scorecard.setdefault(batter, empty_player())
    bowling = scorecard.setdefault(bowler, empty_player())
    # Balls faced and legal bowling deliveries are distinct counters:
    # a no-ball is faced by the batter but does not advance the over; a wide
    # advances neither. See MCP Cricket internal/history/wides_test.go.
    if not event["extra_types"].get("wides"):
        batting["balls"] += 1
    if event["legal"]:
        bowling["legal_balls"] += 1
    runs = event["batter_runs"]
    batting["runs"] += runs
    if not event.get("non_boundary"):
        if runs == 4:
            batting["fours"] += 1
        elif runs == 6:
            batting["sixes"] += 1
    extras = event["extra_types"]
    # Byes and leg-byes are team extras, not runs conceded by the bowler.
    bowling["conceded"] += event["total"] - extras.get("byes", 0) - extras.get("legbyes", 0) - extras.get("penalty", 0)
    if event["total"] == 0:
        bowling["dots"] += 1
    for dismissal in event["dismissals"]:
        out = scorecard.setdefault(dismissal["player_out"], empty_player())
        out["out"] = True
        kind = dismissal["kind"]
        if kind in ("bowled", "lbw"):
            bowling["bowled_lbw"] += 1
        if kind in CREDITED:
            bowling["wickets"] += 1
        if kind == "caught and bowled":
            bowling["catches"] += 1
        if kind == "stumped":
            for fielder in dismissal["fielders"]:
                scorecard.setdefault(fielder["id"], empty_player())["stumpings"] += 1
        elif kind == "caught":
            for fielder in dismissal["fielders"]:
                scorecard.setdefault(fielder["id"], empty_player())["catches"] += 1
        elif kind == "run out":
            if run_out_directness is None:
                raise ValueError("Run-out direct/indirect attribution is not established")
            for index, fielder in enumerate(dismissal["fielders"]):
                role = run_out_directness.get(fielder["id"], run_out_directness.get(str(index)))
                if role not in ("direct", "indirect"):
                    raise ValueError("Every run-out fielder requires direct/indirect evidence")
                scorecard.setdefault(fielder["id"], empty_player())["run_outs_" + role] += 1
        if dismissal["player_out"] in batting_order:
            batting_order.remove(dismissal["player_out"])
    # Runs completed by the batters plus wides/byes/leg-byes move the strike;
    # the mandatory no-ball penalty does not. This applies on no-balls too.
    movement = runs + extras.get("wides", 0) + extras.get("byes", 0) + extras.get("legbyes", 0)
    if movement % 2 and striker_index < 2 and len(batting_order) > 1:
        other = 1 - striker_index
        batting_order[striker_index], batting_order[other] = batting_order[other], batting_order[striker_index]
    return scorecard


def scorecard_fantasy(scorecard, *, participation, roles, match_format="T20"):
    """Return points only for verified participants and platform roles."""
    if not isinstance(participation, dict) or not isinstance(roles, dict):
        raise ValueError("Verified participation and roles required")
    if set(scorecard) - set(participation) or set(scorecard) - set(roles) or set(participation) - set(roles):
        raise ValueError("Missing participation or role evidence")
    if any(type(v) is not bool for v in participation.values()):
        raise ValueError("Explicit boolean participation required")
    result = {}
    for player, eligible in participation.items():
        if roles[player] not in ("WK", "BAT", "AR", "BOWL"):
            raise ValueError("Unknown player role")
        if not eligible:
            continue
        # Eligible players can complete a match without recording any event.
        # Appearance points still apply when the roster is explicitly supplied.
        stats = scorecard.get(player, empty_player())
        result[player] = score_official(match_format=match_format, runs=stats.get("runs", 0),
            fours=stats.get("fours", 0), sixes=stats.get("sixes", 0), balls_faced=stats.get("balls", 0),
            wickets=stats.get("wickets", 0), overs_bowled=stats.get("legal_balls", 0) // 6 + (stats.get("legal_balls", 0) % 6) / 10,
            runs_conceded=stats.get("conceded", 0), dots=stats.get("dots", 0), maidens=stats.get("maidens", 0),
            bowled_lbw=stats.get("bowled_lbw", 0), catches=stats.get("catches", 0),
            stumpings=stats.get("stumpings", 0), run_outs_direct=stats.get("run_outs_direct", 0),
            run_outs_indirect=stats.get("run_outs_indirect", 0),
            was_dismissed=stats.get("out", False), is_playing=True, role=roles[player])["total_points"]
    return {"rule_version": RULE_VERSION, "player_points": result,
            "unverified_participants_excluded": sorted(set(participation) - set(result))}
