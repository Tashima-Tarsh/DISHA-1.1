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

def score_evidence(*, match_format, role, appearance, stats, dismissed, evidence_source, platform="Dream11", scoring_source=None, scoring_version=None):
    platform_config = None
    if platform != "Dream11":
        # HERO11 sharing is explicitly caller-attested, not independently verified.
        from .platform_scoring import profile
        platform_config = profile(platform, source=scoring_source, version=scoring_version)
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
            "rule_source":SOURCE,"evidence_source":evidence_source,"platform":platform,
            "platform_scoring_status": (platform_config or {}).get("status", "REVIEWED_CURRENT_PROFILE"),
            "scoring_equivalence_status": (platform_config or {}).get("status", "NOT_APPLICABLE"),
            "input_evidence_status":"CALLER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED",
            "base_points":result["base_points"],
            "breakdown":{"batting":parts["batting"],"bowling":parts["bowling"],
                         "fielding":parts["fielding"],"appearance":parts["starting_xi"]},
            "historical_contest_reconciled":False}


def reconcile_player_points(*, match_id, player_id, match_format, role, appearance, stats,
                            dismissed, evidence_source, platform_record=None):
    """Arithmetic reconciliation only; never upgrades caller data to independent evidence.

    The explicit supplied role is used to reconstruct points. A platform export,
    when present, must identify the same match, player and scoring profile.
    Scorecard-based platform articles are not actual contest records.
    """
    import math
    import re
    if not isinstance(match_id, str) or not match_id.strip() or not isinstance(player_id, str) or not player_id.strip():
        raise ValueError("Match and player identities required")
    reconstructed = score_evidence(match_format=match_format, role=role, appearance=appearance,
                                   stats=stats, dismissed=dismissed, evidence_source=evidence_source)
    result = {"match_id":match_id,"player_id":player_id,"reconstructed":reconstructed,
              "reconstructed_points_status":"CURRENT_PROFILE_RECONSTRUCTED",
              "platform_points_status":"NOT_SUPPLIED","platform_role_status":"CALLER_SUPPLIED_UNVERIFIED",
              "platform_credits_status":"NOT_SUPPLIED","contest_evidence_status":"NOT_EXECUTED",
              "arithmetic_reconciliation":"NOT_EXECUTED","independent_platform_ground_truth":False,
              "platform_record":None,"difference":None}
    if platform_record is None:
        return result
    required={"match_id","player_id","rule_version","record_kind","source","raw_sha256","points"}
    if not isinstance(platform_record,dict) or not required.issubset(platform_record):
        raise ValueError("Complete platform record provenance required")
    p=platform_record
    if p["match_id"]!=match_id or p["player_id"]!=player_id:
        raise ValueError("Platform record identity mismatch")
    if not isinstance(p["source"],str) or not p["source"].strip() or not isinstance(p["raw_sha256"],str) or not re.fullmatch(r"[a-f0-9]{64}",p["raw_sha256"]):
        raise ValueError("Platform source and raw digest required")
    if p["record_kind"] not in ("CONTEST_EXPORT","SCORECARD_RECONSTRUCTION"):
        raise ValueError("Unknown platform record kind")
    if type(p["points"]) not in (int,float) or not math.isfinite(p["points"]):
        raise ValueError("Invalid platform points")
    if "role" in p:
        if p["role"] not in ROLES:
            raise ValueError("Unknown platform role")
        result["platform_role_status"]="SUPPLIED_MATCH" if p["role"]==role else "SUPPLIED_MISMATCH"
    if "credits" in p:
        credits=p["credits"]
        if type(credits) not in (int,float) or not math.isfinite(credits) or not 0 < credits <= 100:
            raise ValueError("Invalid platform credits")
        result["platform_credits_status"]="SUPPLIED_UNVERIFIED"
    result["platform_record"]={k:p[k] for k in required | ({"role","credits"}&set(p))}
    result["platform_points_status"]="SUPPLIED_CONTEST_EXPORT_UNVERIFIED" if p["record_kind"]=="CONTEST_EXPORT" else "EXTERNAL_RECONSTRUCTION_NOT_CONTEST_GROUND_TRUTH"
    if p["rule_version"]!=RULE_VERSION:
        result["arithmetic_reconciliation"]="INCOMPATIBLE_RULE_PROFILE"
    elif result["platform_role_status"]=="SUPPLIED_MISMATCH":
        result["arithmetic_reconciliation"]="ROLE_MISMATCH"
    else:
        result["difference"]=round(reconstructed["base_points"]-p["points"],10)
        result["arithmetic_reconciliation"]="MATCH" if result["difference"]==0 else "MISMATCH"
    return result
