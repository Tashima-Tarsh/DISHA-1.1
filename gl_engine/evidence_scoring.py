"""Strict current-profile research scoring; not historical contest reconciliation.

Rules checked against Dream11's published T20/ODI table on 2026-12-06.
No defaults for player role, appearance, runs, deliveries, or fielding events.
Unsupported formats and unknown input evidence fail closed.
"""
from .official_scoring import ROLES, score_official

RULE_VERSION = "dream11_t20_odi_reviewed_2026_12_06"
SOURCE = "https://www.dream11.com/cricket/fantasy/points-system"
FIELDS = ("runs","fours","sixes","balls_faced","wickets","bowled_lbw",
          "legal_balls","runs_conceded","maidens","dots","catches","stumpings",
          "run_outs_direct","run_outs_indirect")
APPEARANCES = {"STARTING_XI","ELIGIBLE_PLAYED_SUBSTITUTE","NOT_ELIGIBLE"}

def score_evidence(*, match_format, role, appearance, stats, dismissed, evidence_source):
    if match_format not in {"T20","ODI"}:
        raise ValueError("Only reviewed T20/ODI profiles supported")
    if role not in ROLES or appearance not in APPEARANCES:
        raise ValueError("Explicit verified platform role and appearance required")
    if not isinstance(evidence_source,str) or not evidence_source.strip():
        raise ValueError("Explicit evidence source required")
    if type(dismissed) is not bool or not isinstance(stats,dict) or set(stats)!=set(FIELDS):
        raise ValueError("Complete observed scoring input required")
    if appearance=="NOT_ELIGIBLE" and (dismissed or any(stats.values())):
        raise ValueError("Noneligible player has supplied contributions")
    counts = stats.copy()
    balls = counts.pop("legal_balls")
    if type(balls) is not int or balls < 0:
        raise ValueError("Legal balls must be a nonnegative integer")
    result = score_official(match_format=match_format, role=role,
                            is_playing=appearance!="NOT_ELIGIBLE", was_dismissed=dismissed,
                            overs_bowled=float(f"{balls//6}.{balls%6}"), **counts)
    parts = result["breakdown"]
    return {"status":"CURRENT_PROFILE_SCORE_FROM_SUPPLIED_EVIDENCE","rule_version":RULE_VERSION,
            "rule_source":SOURCE,"evidence_source":evidence_source,
            "input_evidence_status":"CALLER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED",
            "base_points":result["base_points"],
            "breakdown":{"batting":parts["batting"],"bowling":parts["bowling"],
                         "fielding":parts["fielding"],"appearance":parts["starting_xi"]},
            "historical_contest_reconciled":False}
