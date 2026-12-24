"""Independent replay of the nine-event simulator's physical delivery ledger.

This is a structural audit, not full cricket-law or predictive certification.
It never assigns unseen dismissal kinds, fielders or compound extras.
"""
from collections import Counter
from .delivery import FORMAT_OVERS, OUTCOMES


def audit_innings(deliveries, batting_ids, bowling_ids, *, match_format, target=None, fielding_ids=None, wicketkeeper=None, max_overs=None):
    if match_format not in FORMAT_OVERS:
        raise ValueError("Unsupported format")
    if len(batting_ids) != 11 or len(set(batting_ids)) != 11 or not 5 <= len(bowling_ids) <= 11 or len(set(bowling_ids)) != len(bowling_ids) or set(batting_ids) & set(bowling_ids):
        raise ValueError("Invalid participant identities")
    if target is not None and (type(target) is not int or target <= 0):
        raise ValueError("Invalid chase target")
    fielding_ids = list(bowling_ids) if fielding_ids is None else list(fielding_ids)
    if len(set(fielding_ids)) != len(fielding_ids) or not set(bowling_ids) <= set(fielding_ids) or set(batting_ids) & set(fielding_ids):
        raise ValueError("Invalid fielding identities")
    if wicketkeeper is not None and wicketkeeper not in fielding_ids:
        raise ValueError("Invalid wicketkeeper")
    cap = FORMAT_OVERS[match_format] * 6 if max_overs is None else max_overs * 6
    if type(max_overs) not in (int, type(None)) or max_overs is not None and not 1 <= max_overs <= FORMAT_OVERS[match_format]:
        raise ValueError("Invalid reduced-overs audit limit")
    bowler_cap = cap // 5
    runs = wickets = legal = 0
    striker, non_striker, next_batter = 0, 1, 2
    bowled = Counter()
    batter_runs = Counter()
    balls_faced = Counter()
    conceded = Counter()
    credited_wickets = Counter()
    bowled_lbw = Counter()
    catches = Counter()
    stumpings = Counter()
    run_out_direct = Counter()
    run_out_indirect = Counter()
    dots = Counter()
    fours = Counter()
    sixes = Counter()
    maidens = Counter()
    dismissed = set()
    current = last = None
    over_conceded = 0
    free_hit = False
    for i, event in enumerate(deliveries, 1):
        if legal >= cap or wickets >= 10 or (target is not None and runs >= target):
            raise ValueError("Delivery after innings termination")
        if event["physical"] != i or event["legal_before"] != legal or event["runs_before"] != runs or event["wickets_before"] != wickets or event["free_hit_before"] != free_hit:
            raise ValueError("Ledger state mismatch")
        batter, bowler = event["batter"], event["bowler"]
        if batter != batting_ids[striker] or event["non_striker"] != batting_ids[non_striker] or batter in dismissed:
            raise ValueError("Illegal batting transition")
        if bowler not in bowling_ids:
            raise ValueError("Unknown bowler")
        if current is None:
            if bowler == last or bowled[bowler] >= bowler_cap:
                raise ValueError("Illegal bowling change")
            current = bowler
        if bowler != current:
            raise ValueError("Bowler changed mid-over")
        outcome = event["outcome"]
        if outcome not in OUTCOMES:
            raise ValueError("Unsupported delivery outcome")
        if outcome in ("WIDE", "NO_BALL"):
            runs += 1
            conceded[bowler] += 1
            over_conceded += 1
            free_hit = free_hit or outcome == "NO_BALL"
        else:
            if free_hit and outcome == "WICKET" and event.get("dismissal_kind") != "run out":
                raise ValueError("Illegal bowler dismissal on free hit")
            free_hit = False
            legal += 1
            bowled[bowler] += 1
            if bowled[bowler] > bowler_cap:
                raise ValueError("Bowling quota exceeded")
            balls_faced[batter] += 1
            if outcome == "WICKET":
                wickets += 1
                dismissed.add(batter)
                kind = event.get("dismissal_kind")
                if kind != "run out":
                    credited_wickets[bowler] += 1
                if kind in ("bowled", "lbw"):
                    bowled_lbw[bowler] += 1
                attribution = event.get("fielding_attribution")
                if kind == "caught and bowled":
                    if attribution not in (None, bowler):
                        raise ValueError("Invalid caught-and-bowled attribution")
                    catches[bowler] += 1
                elif attribution is not None:
                    if kind in ("caught", "stumped"):
                        if not isinstance(attribution, str) or attribution not in fielding_ids:
                            raise ValueError("Invalid fielder attribution")
                        if kind == "stumped":
                            if attribution != wicketkeeper:
                                raise ValueError("Invalid stumping attribution")
                            stumpings[attribution] += 1
                        else:
                            catches[attribution] += 1
                    elif kind == "run out":
                        if not isinstance(attribution, dict) or not attribution or any(pid not in fielding_ids or v not in ("direct", "indirect") for pid, v in attribution.items()):
                            raise ValueError("Invalid run-out attribution")
                        for pid, directness in attribution.items():
                            (run_out_direct if directness == "direct" else run_out_indirect)[pid] += 1
                    else:
                        raise ValueError("Unexpected fielding attribution")
                dots[bowler] += 1
                if wickets < 10:
                    striker = next_batter
                    next_batter += 1
            else:
                n = int(outcome)
                if target is not None and n < 4 and runs + n > target:
                    raise ValueError("Running continued after the winning run")
                runs += n
                conceded[bowler] += n
                over_conceded += n
                batter_runs[batter] += n
                dots[bowler] += n == 0
                fours[batter] += n == 4
                sixes[batter] += n == 6
                if n % 2:
                    striker, non_striker = non_striker, striker
            if legal % 6 == 0:
                if over_conceded == 0:
                    maidens[bowler] += 1
                over_conceded = 0
                striker, non_striker = non_striker, striker
                last, current = current, None
        if event["legal_after"] != legal or event["runs_after"] != runs or event["wickets_after"] != wickets:
            raise ValueError("Ledger outcome mismatch")
    if legal < cap and wickets < 10 and (target is None or runs < target):
        raise ValueError("Innings ledger ended prematurely")
    return {"runs": runs, "wickets": wickets, "legal_balls": legal,
            "physical_deliveries": len(deliveries), "batting_order": list(batting_ids),
            "target": target, "players": {
                pid: {"runs": batter_runs[pid], "balls": balls_faced[pid],
                      "fours": fours[pid], "sixes": sixes[pid], "out": pid in dismissed,
                      "wickets": credited_wickets[pid], "legal_balls": bowled[pid],
                      "conceded": conceded[pid], "dots": dots[pid], "maidens": maidens[pid],
                      "bowled_lbw": bowled_lbw[pid], "catches": catches[pid], "stumpings": stumpings[pid],
                      "run_outs_direct": run_out_direct[pid], "run_outs_indirect": run_out_indirect[pid]}
                for pid in list(batting_ids) + fielding_ids
            }}


def verify_scorecard(replayed, card):
    if set(replayed["players"]) != set(card):
        raise ValueError("Scorecard player identities mismatch")
    for pid, stats in replayed["players"].items():
        for field, expected in stats.items():
            if card[pid].get(field) != expected:
                raise ValueError("Scorecard disagrees with replay: " + pid + "/" + field)
    return True
