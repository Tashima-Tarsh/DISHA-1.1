"""Canonical cross-archive, point-in-time cricket evidence warehouse."""
from collections import defaultdict
from datetime import date
import json

from .delivery import CREDITED, OUTCOMES, classify, format_phase


def match_date(info):
    return max(date.fromisoformat(value) for value in info["dates"])


def empty_player():
    return {"batting": {"deliveries": 0, "balls_faced": 0, "runs": 0, "dismissals": 0, "dots": 0, "fours": 0, "sixes": 0},
            "bowling": {"deliveries": 0, "legal_balls": 0, "conceded": 0, "wickets": 0},
            "fielding": {"catches": 0, "stumpings": 0, "run_outs": 0},
            "matchups": defaultdict(lambda: {"deliveries": 0, "legal_balls": 0, "runs": 0, "dismissals": 0})}



class CricketEvidenceWarehouse:
    def __init__(self):
        self.matches = {}
        self.sources = set()

    def ingest(self, source, documents):
        if source in self.sources:
            raise ValueError("Duplicate source ingestion: " + source)
        self.sources.add(source)
        for match_id, doc in documents:
            key = (source, match_id)
            if key in self.matches:
                raise ValueError("Duplicate match ID: " + source + "/" + match_id)
            info = doc.get("info", {})
            if not info.get("registry", {}).get("people"):
                raise ValueError("Missing player registry: " + match_id)
            self.matches[key] = doc
        self.sources.add(source)

    def retrieve(self, *, cutoff, match_id=None, gender=None, match_format=None):
        players = defaultdict(empty_player)
        matchups = defaultdict(lambda: {"deliveries": 0, "legal_balls": 0, "runs": 0, "dismissals": 0})
        counts = {"eligible_matches": 0, "excluded_matches": 0, "deliveries": 0, "missing_identity": 0,
                  "players_with_batting": 0, "players_with_bowling": 0, "players_without_batting": 0,
                  "players_without_bowling": 0}
        for (source, mid), doc in self.matches.items():
            if mid == match_id:
                continue
            info = doc["info"]
            if gender and info.get("gender") != gender:
                continue
            if match_format and info.get("match_type") != match_format:
                continue
            if max(match_date(info), date.fromisoformat(doc.get("meta", {}).get("created") or "0001-01-01")) >= cutoff:
                continue
            registry = info["registry"]["people"]
            counts["eligible_matches"] += 1
            for innings in doc.get("innings", []):
                if innings.get("super_over"):
                    continue
                for over in innings.get("overs", []):
                    for row in over.get("deliveries", []):
                        batter, bowler = registry.get(row["batter"]), registry.get(row["bowler"])
                        if not batter or not bowler:
                            counts["missing_identity"] += 1
                            continue
                        counts["deliveries"] += 1
                        stats = players[batter]["batting"]
                        runs = row["runs"]
                        extras = row.get("extras", {})
                        legal = "wides" not in extras and "noballs" not in extras
                        stats["deliveries"] += 1
                        stats["balls_faced"] += "wides" not in extras
                        stats["runs"] += runs["batter"]
                        stats["dots"] += runs["batter"] == 0 and not extras
                        stats["fours"] += runs["batter"] == 4 and not runs.get("non_boundary", False)
                        stats["sixes"] += runs["batter"] == 6 and not runs.get("non_boundary", False)
                        bowling = players[bowler]["bowling"]
                        bowling["deliveries"] += 1
                        bowling["legal_balls"] += legal
                        bowling["conceded"] += runs["total"] - extras.get("byes", 0) - extras.get("legbyes", 0) - extras.get("penalty", 0)
                        # Exclusive labels for the nine-event simulator. Keep original
                        # aggregate fields for consumers of the complete scorecard.
                        fmt = {20: "T20", 50: "ODI", 10: "T10"}.get(info.get("overs"))
                        if fmt and info.get("balls_per_over") == 6:
                            phase = format_phase(over["over"], fmt)
                            event = classify(row)
                            for record in (stats, bowling):
                                if event is None:
                                    record["excluded"] = record.get("excluded", 0) + 1
                                else:
                                    bins = record.setdefault("events", {}).setdefault(phase, [0] * len(OUTCOMES))
                                    bins[OUTCOMES.index(event)] += 1
                        pair = matchups[(batter, bowler)]
                        pair["deliveries"] += 1
                        pair["legal_balls"] += legal
                        pair["runs"] += runs["batter"]
                        for wicket in row.get("wickets", []):
                            if wicket.get("player_out") == row["batter"]:
                                stats["dismissals"] += 1
                                pair["dismissals"] += 1
                            if wicket.get("kind") in CREDITED:
                                bowling["wickets"] += 1
                            if wicket.get("kind") == "caught and bowled" and not wicket.get("fielders"):
                                players[bowler]["fielding"]["catches"] += 1
                            for fielder in wicket.get("fielders", []):
                                pid = registry.get(fielder.get("name"))
                                if not pid:
                                    continue
                                kind = wicket.get("kind")
                                if kind in ("caught", "caught and bowled"):
                                    players[pid]["fielding"]["catches"] += 1
                                elif kind == "stumped":
                                    players[pid]["fielding"]["stumpings"] += 1
                                elif kind == "run out":
                                    players[pid]["fielding"]["run_outs"] += 1
        counts["players_with_batting"] = sum(p["batting"]["deliveries"] > 0 for p in players.values())
        counts["players_with_bowling"] = sum(p["bowling"]["deliveries"] > 0 for p in players.values())
        counts["players_without_batting"] = sum(p["batting"]["deliveries"] == 0 for p in players.values())
        counts["players_without_bowling"] = sum(p["bowling"]["deliveries"] == 0 for p in players.values())
        return {"players": players, "matchups": {f"{batter}|{bowler}": value for (batter, bowler), value in matchups.items()}, "counts": counts, "as_of": cutoff.isoformat()}
