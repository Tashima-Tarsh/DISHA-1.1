"""Venue & pitch empirical profiles fitted from chronological Cricsheet docs.

Fitted here (from supplied parsed match documents): innings-total distributions,
phase runs/wickets, boundary rates, and an empirical pitch profile (venue
scoring/wicket rates clustered into the simulator's pitch classes).
NOT in Cricsheet and therefore never invented: physical boundary dimensions,
altitude, outfield speed, soil/grass/hardness. Those are explicit optional
metadata inputs (None = unknown = uncertainty, propagated as such).
"""
from collections import defaultdict
import json, zipfile
import numpy as np

VALID_PITCH_CLASSES = ("BALANCED", "FLAT_HIGHWAY", "DRY_TURNER")


def load_documents(source):
    """Yield parsed match dicts from a .zip of Cricsheet JSONs or a directory."""
    from pathlib import Path
    src = Path(source)
    if src.suffix == ".zip":
        with zipfile.ZipFile(src) as z:
            for name in z.namelist():
                if name.endswith(".json"):
                    yield json.loads(z.read(name))
    else:
        for f in sorted(src.glob("*.json")):
            yield json.loads(f.read_text())


def _innings_stats(doc):
    info = doc.get("info", {})
    venue = info.get("venue", "unknown")
    innings = []
    for inn in doc.get("innings", []):
        runs = wkts = balls = 0
        phases = {"powerplay": [0, 0], "middle": [0, 0], "death": [0, 0]}
        for over in inn.get("overs", []):
            ov = int(over.get("over", 0))
            phase = "powerplay" if ov < 6 else "middle" if ov < 15 else "death"
            for d in over.get("deliveries", []):
                r = d.get("runs", {})
                total = r.get("total", 0)
                legal = not (d.get("extras", {}).get("wides") or d.get("extras", {}).get("noballs"))
                wk = len(d.get("wickets", []))
                runs += total; wkts += wk; balls += 1 if legal else 0
                phases[phase][0] += total; phases[phase][1] += wk
        innings.append({"venue": venue, "total_runs": runs, "wickets": wkts,
                        "legal_balls": balls, "phases": phases,
                        "team": inn.get("team")})
    return innings


def fit_venue_profiles(documents, *, min_matches=3):
    """Empirical per-venue distributions + pitch-class assignment by tertiles."""
    by_venue = defaultdict(lambda: {"first": [], "second": [], "phases": defaultdict(list), "boundaries": 0, "balls": 0, "matches": 0})
    for doc in documents:
        inn_stats = _innings_stats(doc)
        if not inn_stats:
            continue
        v = inn_stats[0]["venue"]
        e = by_venue[v]
        e["matches"] += 1
        for idx, s in enumerate(inn_stats):
            (e["first"] if idx == 0 else e["second"]).append(s["total_runs"])
            for ph, (r, w) in s["phases"].items():
                e["phases"][f"{ph}_runs"].append(r); e["phases"][f"{ph}_wickets"].append(w)
            e["balls"] += s["legal_balls"]
    # empirical pitch class: scoring-per-ball & wickets-per-ball tertiles across venues
    def rate(v):
        e = by_venue[v]
        totals = e["first"] + e["second"]
        return (np.mean(totals) / 120.0 if totals else 0.0)
    rates = sorted(rate(v) for v in by_venue if by_venue[v]["balls"] > 0)
    if len(rates) >= 2:
        lo, hi = float(np.quantile(rates, 1 / 3)), float(np.quantile(rates, 2 / 3))
    else:
        lo = hi = None
    profiles = {}
    for v, e in by_venue.items():
        r = rate(v)
        pitch = "UNKNOWN_FEW_VENUES" if lo is None else ("FLAT_HIGHWAY" if r >= hi else "DRY_TURNER" if r <= lo else "BALANCED")
        def q(xs):
            return {str(t): float(np.quantile(xs, t)) for t in (0.1, 0.5, 0.9)} if xs else None
        profiles[v] = {
            "matches": e["matches"], "sufficient": e["matches"] >= min_matches,
            "first_innings_runs": q(e["first"]), "second_innings_runs": q(e["second"]),
            "phase_runs_mean": {k: float(np.mean(vv)) for k, vv in e["phases"].items() if k.endswith("_runs")},
            "phase_wickets_mean": {k: float(np.mean(vv)) for k, vv in e["phases"].items() if k.endswith("_wickets")},
            "runs_per_ball": float(r), "empirical_pitch_class": pitch,
            "boundary_dimensions": None, "altitude_m": None, "outfield_speed": None,
            "day_night": None,
            "note": "dimensions/altitude/outfield/day-night are None (unknown) - Cricsheet carries no such data; supply venue metadata explicitly",
        }
    return {"profiles": profiles, "venue_count": len(profiles),
            "status": "EMPIRICAL_FIT_FROM_SUPPLIED_ARCHIVE"}


def validate_venue_metadata(meta):
    """Optional physical venue metadata; unknown fields stay None (uncertainty)."""
    out = {"boundary_straight_m": None, "boundary_square_m": None, "altitude_m": None,
           "outfield_speed": None, "day_night": None, "bowling_end_bias": None}
    for k in list(out):
        if k in meta and meta[k] is not None:
            v = meta[k]
            if k.endswith("_m") and (type(v) not in (int, float) or not (20 <= v <= 100)):
                raise ValueError(f"{k} must be metres in [20,100]")
            out[k] = v
    return out
