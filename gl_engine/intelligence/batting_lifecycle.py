"""Batting lifecycle & opportunity buckets fitted from ball-by-ball docs.

Empirical (shrunk toward global): dismissal rate, scoring rate, dot rate and
boundary rate by balls-faced bucket [1-5, 6-10, 11-20, 21-30, 31+], plus
reach probabilities. Length/variation splits (short/yorker/slower) and
bowler-style splits are NOT in Cricsheet: they are explicit optional inputs
in delivery features and stay unknown (never zero) when absent.
"""
from collections import defaultdict
import numpy as np

BUCKETS = [(1, 5), (6, 10), (11, 20), (21, 30), (31, 999)]


def _bucket(balls_faced):
    for lo, hi in BUCKETS:
        if lo <= balls_faced <= hi:
            return f"{lo}-{hi if hi < 999 else '+'}"
    return "31+"


def fit_batting_lifecycle(documents, *, strength=200.0):
    stats = defaultdict(lambda: {"balls": 0, "runs": 0, "dismissals": 0, "dots": 0, "boundaries": 0})
    reach = defaultdict(int); starts = 0
    for doc in documents:
        for inn in doc.get("innings", []):
            faced = defaultdict(int)
            for over in inn.get("overs", []):
                for d in over.get("deliveries", []):
                    if d.get("extras", {}).get("wides") or d.get("extras", {}).get("noballs"):
                        continue
                    batter = d.get("batter")
                    faced[batter] += 1
                    b = _bucket(faced[batter])
                    s = stats[b]; s["balls"] += 1
                    r = d.get("runs", {}); br = r.get("batter", 0)
                    s["runs"] += br
                    if br == 0: s["dots"] += 1
                    if br in (4, 6): s["boundaries"] += 1
                    for w in d.get("wickets", []):
                        if w.get("player_out") == batter:
                            s["dismissals"] += 1
            starts += len(faced)
            for pid, n in faced.items():
                for lo, hi in BUCKETS:
                    if n >= lo:
                        reach[f"{lo}-{hi if hi < 999 else '+'}"] += 1
    total_balls = sum(s["balls"] for s in stats.values()) or 1
    g = {"dismissal_per_ball": sum(s["dismissals"] for s in stats.values()) / total_balls,
         "runs_per_ball": sum(s["runs"] for s in stats.values()) / total_balls}
    out = {}
    for b, s in stats.items():
        n = s["balls"]
        out[b] = {
            "balls": n,
            "dismissal_rate_shrunk": (s["dismissals"] + strength * g["dismissal_per_ball"]) / (n + strength),
            "runs_per_ball_shrunk": (s["runs"] + strength * g["runs_per_ball"]) / (n + strength),
            "dot_rate": s["dots"] / n if n else None,
            "boundary_rate": s["boundaries"] / n if n else None,
            "reach_probability": reach[b] / starts if starts else None,
        }
    return {"buckets": out, "global": g, "innings_starts": starts,
            "status": "EMPIRICAL_SHRUNK_FIT_FROM_SUPPLIED_ARCHIVE",
            "length_variation_inputs": "short/full/yorker/slower-ball splits require ball-tracking data (absent); delivery features accept them optionally, unknown when absent"}
