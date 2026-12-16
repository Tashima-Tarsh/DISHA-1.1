"""Universal cricket archive registry and chronological validation contracts.

Archive eligibility checks independently adapted from CRIC-LAB's
src/data_validation.py (MIT; blob 4458d563b08cd6f0a4ecee559ea3a91b41a86328).
Raw archival coverage is separate from evaluation eligibility.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CompetitionKey:
    format: str
    competition: str
    gender: str


def competition_key(info):
    event = info.get("event") or {}
    event_name = event.get("name") if isinstance(event, dict) else event
    name = event_name or info.get("competition") or info.get("match_type") or "UNKNOWN"
    return CompetitionKey(info.get("match_type") or "UNKNOWN", name, info.get("gender") or "UNKNOWN")


def format_rules(info):
    """Return known format rules; never silently treat an unknown format as T20."""
    name = str(competition_key(info).competition).lower()
    match_type = str(info.get("match_type") or "").upper()
    if "hundred" in name or match_type == "HUNDRED":
        return {"legal_balls_per_innings": 100, "balls_per_over": 5, "max_bowler_allocation": 20}
    if match_type == "ODI":
        return {"legal_balls_per_innings": 300, "balls_per_over": 6, "max_bowler_allocation": 60}
    if match_type == "TEST":
        return {"legal_balls_per_innings": None, "balls_per_over": 6, "max_bowler_allocation": None}
    if match_type in {"T20", "IT20", "T20I"}:
        return {"legal_balls_per_innings": 120, "balls_per_over": 6, "max_bowler_allocation": 24}
    raise ValueError("Unsupported match format: " + str(info.get("match_type")))


def partition_for(match_date, *, train_end, calibration_end):
    if train_end > calibration_end:
        raise ValueError("Training cutoff must not follow calibration cutoff")
    if match_date < train_end:
        return "train"
    if match_date < calibration_end:
        return "calibration"
    return "test"


def _nonnegative_integer(value):
    return type(value) is int and value >= 0


def archive_structure_errors(document):
    """Check source structure and run accounting, not match-result eligibility."""
    if not isinstance(document, dict) or not isinstance(document.get("info"), dict):
        return ["missing_info"]
    teams = document["info"].get("teams")
    if not isinstance(teams, list) or len(teams) != 2 or not all(isinstance(t, str) and t for t in teams) or teams[0] == teams[1]:
        return ["invalid_teams"]
    innings = document.get("innings")
    if not isinstance(innings, list) or not innings:
        return ["missing_innings"]
    errors = set()
    for inning in innings:
        if not isinstance(inning, dict) or inning.get("team") not in teams or not isinstance(inning.get("overs"), list):
            errors.add("invalid_innings")
            continue
        for over in inning["overs"]:
            if not isinstance(over, dict) or not _nonnegative_integer(over.get("over")) or not isinstance(over.get("deliveries"), list):
                errors.add("invalid_over")
                continue
            for delivery in over["deliveries"]:
                if not isinstance(delivery, dict) or not delivery.get("batter") or not delivery.get("bowler"):
                    errors.add("invalid_delivery")
                    continue
                runs = delivery.get("runs")
                if not isinstance(runs, dict) or not all(_nonnegative_integer(runs.get(k)) for k in ("batter", "extras", "total")):
                    errors.add("invalid_runs")
                elif runs["batter"] + runs["extras"] != runs["total"]:
                    errors.add("run_total_mismatch")
                extras = delivery.get("extras", {})
                if not isinstance(extras, dict) or not all(_nonnegative_integer(v) for v in extras.values()):
                    errors.add("invalid_extras")
                wickets = delivery.get("wickets", [])
                if not isinstance(wickets, list) or any(not isinstance(w, dict) or not w.get("kind") or not w.get("player_out") for w in wickets):
                    errors.add("invalid_wickets")
    return sorted(errors)


def _new_counts():
    return {"matches": 0, "deliveries": 0, "players": set(), "dates": [],
            "missing_registry": 0, "missing_venue": 0, "missing_toss": 0,
            "duplicate_match_ids": 0, "invalid_structure": 0}


def audit_archive(documents, *, gender="male", match_format=None):
    """Count unique matches in actual competition cohorts after filtering.

    Duplicate IDs within a source do not inflate coverage. Invalid structures
    remain counted as archival records but cannot silently qualify for evaluation.
    """
    rows = []
    for source, matches in documents:
        cohorts = {}
        seen = {}
        for mid, doc in matches:
            info = doc.get("info", {}) if isinstance(doc, dict) else {}
            if not isinstance(info, dict):
                info = {}
            if gender and info.get("gender") != gender:
                continue
            if match_format and info.get("match_type") != match_format:
                continue
            key = competition_key(info)
            counts = cohorts.setdefault(key, _new_counts())
            mid = str(mid)
            if mid in seen:
                cohorts[seen[mid]]["duplicate_match_ids"] += 1
                if seen[mid] != key:
                    counts["duplicate_match_ids"] += 1
                continue
            seen[mid] = key
            counts["matches"] += 1
            errors = archive_structure_errors(doc)
            counts["invalid_structure"] += bool(errors)
            if not errors:
                counts["deliveries"] += sum(len(over["deliveries"]) for inning in doc["innings"] for over in inning["overs"])
            dates = info.get("dates") or []
            if isinstance(dates, list):
                counts["dates"].extend(str(d) for d in dates if d)
            registry = info.get("registry") or {}
            people = registry.get("people") if isinstance(registry, dict) else {}
            if isinstance(people, dict):
                counts["players"].update(str(v) for v in people.values() if v)
            counts["missing_registry"] += not isinstance(people, dict) or not bool(people)
            counts["missing_venue"] += not bool(info.get("venue"))
            counts["missing_toss"] += not bool(info.get("toss"))
        rows.extend((source, key, counts) for key, counts in cohorts.items())
    return rows


def quality_status(row, minimum_matches=30):
    source, key, counts = row
    if counts.get("invalid_structure") or counts.get("duplicate_match_ids"):
        return "INVALID_OR_DUPLICATE_ARCHIVE_RECORDS"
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
            "missing_toss": counts["missing_toss"], "duplicate_match_ids": counts.get("duplicate_match_ids", 0),
            "invalid_structure": counts.get("invalid_structure", 0), "status": quality_status(row)}
