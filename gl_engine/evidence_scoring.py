"""Strict current-profile research scoring; not historical contest reconciliation.

Rules checked against Dream11's published T20/ODI table on 2026-12-06.
No defaults for player role, appearance, runs, deliveries, or fielding events.
Unsupported formats and unknown input evidence fail closed.
"""
from .official_scoring import _strike_rate, _economy, _threshold_bonus, MILESTONES, WICKET_HAUL

RULE_VERSION = "dream11_t20_odi_reviewed_2026_12_06"
SOURCE = "https://www.dream11.com/cricket/fantasy/points-system"
FIELDS = ("runs","fours","sixes","balls_faced","wickets","bowled_lbw",
          "legal_balls","runs_conceded","maidens","dots","catches","stumpings",
          "run_outs_direct","run_outs_indirect")
ROLES = {"BAT","WK","AR","BOWL"}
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
    if any(type(v) is not int or v<0 for v in stats.values()):
        raise ValueError("Scoring counts must be nonnegative integers")
    s=stats
    if s["fours"]*4+s["sixes"]*6>s["runs"] or s["fours"]+s["sixes"]>s["balls_faced"]:
        raise ValueError("Inconsistent boundaries")
    if s["bowled_lbw"]>s["wickets"] or s["dots"]>s["legal_balls"] or s["maidens"]*6>s["legal_balls"]:
        raise ValueError("Inconsistent bowling counts")
    if appearance=="NOT_ELIGIBLE" and (dismissed or any(s.values())):
        raise ValueError("Noneligible player has supplied contributions")
    overs=float(f'{s["legal_balls"]//6}.{s["legal_balls"]%6}')
    bat=s["runs"]+4*s["fours"]+6*s["sixes"]+_threshold_bonus(s["runs"],MILESTONES[match_format])
    if role!="BOWL":
        if dismissed and s["runs"]==0:
            bat-=2 if match_format=="T20" else 3
        bat+=_strike_rate(match_format,s["runs"],s["balls_faced"])
    bowl=30*s["wickets"]+8*s["bowled_lbw"]+_threshold_bonus(s["wickets"],WICKET_HAUL[match_format])
    bowl+=s["dots"] if match_format=="T20" else s["dots"]//3
    bowl+=s["maidens"]*(12 if match_format=="T20" else 4)
    bowl+=_economy(match_format,s["runs_conceded"],overs)
    field=8*s["catches"]+(4 if s["catches"]>=3 else 0)+12*s["stumpings"]+12*s["run_outs_direct"]+6*s["run_outs_indirect"]
    playing=0 if appearance=="NOT_ELIGIBLE" else 4
    return {"status":"CURRENT_PROFILE_SCORE_FROM_SUPPLIED_EVIDENCE","rule_version":RULE_VERSION,
            "rule_source":SOURCE,"evidence_source":evidence_source,
            "input_evidence_status":"CALLER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED",
            "base_points":bat+bowl+field+playing,
            "breakdown":{"batting":bat,"bowling":bowl,"fielding":field,"appearance":playing},
            "historical_contest_reconciled":False}
