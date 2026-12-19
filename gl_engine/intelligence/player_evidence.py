"""Observed player-specific cricket evidence with chronological separation."""
from collections import Counter, defaultdict
from datetime import date

from .delivery import _documents, _eligible, format_phase


def empty_stats():
    return {"deliveries": 0, "runs": 0, "dots": 0, "fours": 0, "sixes": 0, "dismissals": 0,
            "bowling_deliveries": 0, "conceded": 0, "wickets": 0, "phase": defaultdict(lambda: {"deliveries": 0, "runs": 0}),
            "fielding_catches": 0, "stumpings": 0, "run_outs": 0, "dismissal_types": Counter()}


def build_player_evidence(sources, *, gender="male", before=None, match_format="T20"):
    players = defaultdict(empty_stats)
    matchups = defaultdict(lambda: {"deliveries": 0, "runs": 0, "dismissals": 0})
    seen = set()
    for source in sources:
        for mid, raw in _documents(source):
            import json
            doc = json.loads(raw)
            info = doc.get("info", {})
            if not _eligible(info, gender, match_format):
                continue
            if mid in seen:
                raise ValueError("Duplicate match ID: " + mid)
            seen.add(mid)
            match_date = max(date.fromisoformat(value) for value in info["dates"])
            if before and match_date >= before:
                continue
            registry = info["registry"]["people"]
            for innings in doc["innings"]:
                for over in innings["overs"]:
                    phase = format_phase(over["over"], match_format)
                    for row in over["deliveries"]:
                        batter = registry.get(row["batter"])
                        bowler = registry.get(row["bowler"])
                        if not batter or not bowler:
                            continue
                        runs = row["runs"]
                        total = runs["total"]
                        batter_runs = runs["batter"]
                        stats = players[batter]
                        stats["deliveries"] += 1
                        stats["runs"] += batter_runs
                        stats["dots"] += batter_runs == 0 and not row.get("extras")
                        stats["fours"] += batter_runs == 4 and not runs.get("non_boundary", False)
                        stats["sixes"] += batter_runs == 6 and not runs.get("non_boundary", False)
                        stats["phase"][phase]["deliveries"] += 1
                        stats["phase"][phase]["runs"] += batter_runs
                        bowler_stats = players[bowler]
                        bowler_stats["bowling_deliveries"] += 1
                        bowler_stats["conceded"] += total - row.get("extras", {}).get("byes", 0) - row.get("extras", {}).get("legbyes", 0)
                        matchup = matchups[(batter, bowler)]
                        matchup["deliveries"] += 1
                        matchup["runs"] += batter_runs
                        for wicket in row.get("wickets", []):
                            if wicket.get("player_out") == row["batter"]:
                                stats["dismissals"] += 1
                                matchup["dismissals"] += 1
                            if wicket.get("kind") in ("bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"):
                                bowler_stats["wickets"] += 1
                            stats["dismissal_types"][wicket.get("kind", "unknown")] += 1
                            for fielder in wicket.get("fielders", []):
                                pid = registry.get(fielder.get("name"))
                                if not pid:
                                    continue
                                kind = wicket.get("kind")
                                if kind in ("caught", "caught and bowled"):
                                    players[pid]["fielding_catches"] += 1
                                elif kind == "stumped":
                                    players[pid]["stumpings"] += 1
                                elif kind == "run out":
                                    players[pid]["run_outs"] += 1
    return {"schema_version": 1, "gender": gender, "match_format": match_format,
            "matches": len(seen), "players": players,
            "matchups": {f"{batter}|{bowler}": stats for (batter, bowler), stats in matchups.items()},
            "as_of": before.isoformat() if before else None,
            "uncertainty": "Observed aggregates; sparse-player estimates require shrinkage and independent validation"}
