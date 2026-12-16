"""Universal cricket archive registry and chronological validation contracts."""
from dataclasses import dataclass
from datetime import date
import json


@dataclass(frozen=True)
class CompetitionKey:
    format: str
    competition: str
    gender: str


def competition_key(info):
    event = info.get("event", {})
    name = event.get("name") or info.get("competition") or info.get("match_type")
    return CompetitionKey(info.get("match_type"), name, info.get("gender"))


def format_rules(info):
    """Return competition-specific playing rules without conflating T20 and Hundred."""
    name = (info.get("event", {}).get("name") or info.get("competition") or "").lower()
    if "hundred" in name:
        return {"legal_balls_per_innings": 100, "balls_per_over": 5, "max_bowler_allocation": 20}
    if info.get("match_type") == "ODI":
        return {"legal_balls_per_innings": 300, "balls_per_over": 6, "max_bowler_allocation": 60}
    if info.get("match_type") == "Test":
        return {"legal_balls_per_innings": None, "balls_per_over": 6, "max_bowler_allocation": None}
    return {"legal_balls_per_innings": 120, "balls_per_over": 6, "max_bowler_allocation": 24}


def partition_for(match_date, *, train_end, calibration_end):
    if match_date < train_end:
        return "train"
    if match_date < calibration_end:
        return "calibration"
    return "test"


def audit_archive(documents, *, gender="male", match_format=None):
    """Return coverage and quality metrics without assuming every source is complete."""
    rows = []
    for source, matches in documents:
        if not matches:
            continue
        counts = {"matches": len(matches), "deliveries": 0, "players": set(), "dates": [],
                  "missing_registry": 0, "missing_venue": 0, "missing_toss": 0,
                  "duplicate_match_ids": 0}
        for mid, doc in matches:
            info = doc.get("info", {})
            if gender and info.get("gender") != gender:
                continue
            if match_format and info.get("match_type") != match_format:
                continue
            key = competition_key(info)
            counts["deliveries"] += sum(len(over.get("deliveries", [])) for innings in doc.get("innings", [])
                                       for over in innings.get("overs", []))
            counts["dates"].extend(info.get("dates", []))
            counts["players"].update(info.get("registry", {}).get("people", {}).values())
            counts["missing_registry"] += not bool(info.get("registry", {}).get("people"))
            counts["missing_venue"] += not bool(info.get("venue"))
            counts["missing_toss"] += not bool(info.get("toss"))
        rows.append((source, key, counts))
    return rows


def quality_status(row, minimum_matches=30):
    source, key, counts = row
    if counts["matches"] < minimum_matches:
        return "INSUFFICIENT_EVIDENCE"
    if counts["missing_registry"] or counts["missing_venue"]:
        return "INCOMPLETE_METADATA"
    return "ELIGIBLE_FOR_INDEPENDENT_VALIDATION"


def serialize(row):
    source, key, counts = row
    return {"source": source, "format": key.format, "competition": key.competition,
            "gender": key.gender, "matches": counts["matches"], "deliveries": counts["deliveries"],
            "players": len(counts["players"]), "date_min": min(counts["dates"]) if counts["dates"] else None,
            "date_max": max(counts["dates"]) if counts["dates"] else None,
            "missing_registry": counts["missing_registry"], "missing_venue": counts["missing_venue"],
            "missing_toss": counts["missing_toss"], "status": quality_status(row)}
