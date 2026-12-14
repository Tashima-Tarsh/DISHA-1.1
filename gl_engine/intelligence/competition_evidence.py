"""Competition-specific observed player evidence for conditional simulation."""
from collections import Counter, defaultdict
from datetime import date
import json


def build_competition_evidence(source, *, gender="male", match_format="T20", before=None):
    players = defaultdict(lambda: {"batting": {"deliveries": 0, "runs": 0, "dismissals": 0, "dots": 0, "fours": 0, "sixes": 0},
                                   "bowling": {"deliveries": 0, "conceded": 0, "wickets": 0},
                                   "matchups": defaultdict(lambda: {"deliveries": 0, "runs": 0, "dismissals": 0}),
                                   "phase": defaultdict(lambda: {"deliveries": 0, "runs": 0})})
    matches = 0
    for match_id, raw in __import__("gl_engine.intelligence.delivery", fromlist=["_documents"])._documents(source):
        doc = json.loads(raw)
        info = doc["info"]
        if info.get("gender") != gender or info.get("match_type") != match_format:
            continue
        match_date = max(date.fromisoformat(value) for value in info["dates"])
        if before and match_date >= before:
            continue
        registry = info["registry"]["people"]
        matches += 1
        for innings_index, innings in enumerate(doc["innings"], 1):
            for over in innings["overs"]:
                phase = "POWERPLAY" if over["over"] < 6 else "MIDDLE" if over["over"] < 15 else "DEATH"
                for row in over["deliveries"]:
                    batter, bowler = registry.get(row["batter"]), registry.get(row["bowler"])
                    if not batter or not bowler:
                        continue
                    runs = row["runs"]
                    stats = players[batter]
                    stats["batting"]["deliveries"] += 1
                    stats["batting"]["runs"] += runs["batter"]
                    stats["batting"]["dots"] += runs["batter"] == 0 and not row.get("extras")
                    stats["batting"]["fours"] += runs["batter"] == 4 and not runs.get("non_boundary", False)
                    stats["batting"]["sixes"] += runs["batter"] == 6 and not runs.get("non_boundary", False)
                    stats["phase"][phase]["deliveries"] += 1
                    stats["phase"][phase]["runs"] += runs["batter"]
                    matchup = stats["matchups"][bowler]
                    matchup["deliveries"] += 1
                    matchup["runs"] += runs["batter"]
                    bowling = players[bowler]["bowling"]
                    bowling["deliveries"] += 1
                    bowling["conceded"] += runs["total"] - row.get("extras", {}).get("byes", 0) - row.get("extras", {}).get("legbyes", 0)
                    for wicket in row.get("wickets", []):
                        if wicket.get("player_out") == row["batter"]:
                            stats["batting"]["dismissals"] += 1
                            matchup["dismissals"] += 1
                        if wicket.get("kind") != "run out":
                            bowling["wickets"] += 1
    if not matches:
        raise ValueError("No pre-match competition evidence available for the requested cutoff")
    return {"schema_version": 1, "matches": matches, "players": players, "as_of": before.isoformat() if before else None,
            "uncertainty": "Observed competition-specific aggregates; sparse evidence requires shrinkage"}
