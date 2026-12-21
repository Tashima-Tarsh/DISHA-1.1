"""Canonical format-specific replay and accounting contracts."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ReplayRules:
    match_format: str
    balls_per_set: int
    innings_limit: int | None
    sets_limit: int | None
    scoring_format: str


def replay_rules(info):
    match_type = info.get("match_type")
    event_name = (info.get("event", {}).get("name") or info.get("competition") or "").lower()
    if "hundred" in event_name or info.get("balls_per_over") == 5:
        return ReplayRules("HUNDRED", 5, 2, 20, "HUNDRED")
    if match_type in ("T20", "IT20"):
        return ReplayRules("T20", 6, 2, 20, "T20")
    if match_type == "ODI":
        return ReplayRules("ODI", 6, 2, 50, "ODI")
    if match_type == "Test":
        return ReplayRules("TEST", 6, 4, None, "TEST")
    raise ValueError("Unsupported match format: " + str(match_type))


def score_format(rules):
    if rules.scoring_format not in ("T20", "ODI"):
        raise ValueError("Fantasy scoring profile is not verified for " + rules.match_format)
    return rules.scoring_format


def validate_historical_structure(document, rules):
    info = document["info"]
    if info.get("balls_per_over") not in (None, rules.balls_per_set):
        raise ValueError("Source over/set size does not match format rules")
    if rules.sets_limit is not None:
        for innings in document.get("innings", []):
            if len(innings.get("overs", [])) > rules.sets_limit:
                raise ValueError("Innings exceeds format set limit")
    return True
