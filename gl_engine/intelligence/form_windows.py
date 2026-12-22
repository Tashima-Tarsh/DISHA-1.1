"""Leakage-safe recency form windows from chronological per-match records.

Input records: {"date": "YYYY-MM-DD", "player": id, "venue": str,
"opposition": str, "fantasy_points": float, "role": str, ...}.
All aggregates use only records with date < as_of (strictly before the match).
"""
from collections import defaultdict
import numpy as np


def _mean(xs):
    return float(np.mean(xs)) if xs else None


def form_windows(records, *, as_of_date, player=None, venue=None, opposition=None):
    hist = [r for r in records if r["date"] < as_of_date and (player is None or r["player"] == player)]
    hist.sort(key=lambda r: r["date"])
    pts = [float(r["fantasy_points"]) for r in hist]
    venue_rec = [r for r in hist if venue and r.get("venue") == venue]
    opp_rec = [r for r in hist if opposition and r.get("opposition") == opposition]
    return {
        "as_of": as_of_date, "n_prior_matches": len(hist),
        "last_5_mean": _mean(pts[-5:]), "last_10_mean": _mean(pts[-10:]),
        "career_mean": _mean(pts),
        "season_mean": _mean([float(r["fantasy_points"]) for r in hist if r["date"][:4] == as_of_date[:4]]),
        "recent_venue_mean": _mean([float(r["fantasy_points"]) for r in venue_rec]),
        "vs_opposition_mean": _mean([float(r["fantasy_points"]) for r in opp_rec]),
        "prior_dates": [r["date"] for r in hist],
        "status": "CHRONOLOGY_SAFE_AGGREGATES_ONLY_PRIOR_RECORDS",
    }


def role_change_history(records, *, as_of_date, player):
    """Prior role/position changes (strictly before as_of) from record history."""
    hist = sorted([r for r in records if r["date"] < as_of_date and r["player"] == player],
                  key=lambda r: r["date"])
    changes = []
    for a, b in zip(hist, hist[1:]):
        if a.get("role") != b.get("role"):
            changes.append({"date": b["date"], "from": a.get("role"), "to": b.get("role")})
    return {"changes": changes, "n_role_changes": len(changes),
            "batting_position_changes": sum(1 for a, b in zip(hist, hist[1:])
                                            if a.get("batting_position") != b.get("batting_position")
                                            and a.get("batting_position") is not None and b.get("batting_position") is not None),
            "status": "PRIOR_HISTORY_ONLY"}
