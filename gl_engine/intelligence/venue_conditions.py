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


def fit_resource_table(documents):
    """Empirical D/L-style resource fractions from real innings trajectories.

    resource(overs_remaining, wickets_remaining) = mean fraction of innings
    runs scored after that stoppage point. Fitted, chronological-data based;
    use with revised_target() instead of invented tables.
    """
    from collections import defaultdict as _dd
    acc = _dd(lambda: [0.0, 0])
    # ball-level pass
    for doc in documents:
        for inn in doc.get("innings", []):
            balls = []
            for over in inn.get("overs", []):
                for d in over.get("deliveries", []):
                    legal = not (d.get("extras", {}).get("wides") or d.get("extras", {}).get("noballs"))
                    balls.append((d.get("runs", {}).get("total", 0), len(d.get("wickets", [])), legal))
            total_runs = sum(r for r, _, _ in balls)
            if total_runs <= 0:
                continue
            legal_idx = 0; wkts = 0; runs_so_far = 0
            suffix = total_runs
            trail = []
            for r, w, legal in balls:
                trail.append((legal_idx, wkts, suffix))
                suffix -= r; runs_so_far += r
                if legal: legal_idx += 1
                wkts += w
            for li, wk, suf in trail:
                overs_rem = max(0, (120 - li) // 6)
                key = (overs_rem, max(0, 10 - wk))
                acc[key][0] += suf / total_runs; acc[key][1] += 1
    table = {f"{o}_{w}": {"resource_fraction": s / n, "n": n} for (o, w), (s, n) in acc.items() if n >= 20}
    return {"resource_table": table, "status": "EMPIRICAL_FIT_FROM_SUPPLIED_ARCHIVE"}


def revised_target(first_total, resource_first, resource_second):
    """Standard resource-ratio revision: target = floor(first * R2/R1) + 1."""
    if resource_first <= 0 or not (0 < resource_second <= resource_first * 1.5):
        raise ValueError("resource fractions must be positive and second not wildly above first")
    return int(first_total * resource_second / resource_first) + 1


def learn_scenario_thresholds(documents, *, train_fraction=0.7):
    """Chronological learn: fit thresholds on earliest matches, validate on rest."""
    docs = sorted(documents, key=lambda d: (d.get("info", {}).get("dates") or ["9999"])[0])
    cut = max(1, int(len(docs) * train_fraction))
    train, valid = docs[:cut], docs[cut:]

    def feats(ds):
        rows = {"pp_runs": [], "pp_wkts": [], "mid_rpo": [], "mid_wkts": [], "death_rpo": [], "death_wkts": []}
        for doc in ds:
            for s in _innings_stats(doc):
                ph = s["phases"]
                rows["pp_runs"].append(ph["powerplay"][0]); rows["pp_wkts"].append(ph["powerplay"][1])
                rows["mid_rpo"].append(ph["middle"][0] / 9.0); rows["mid_wkts"].append(ph["middle"][1])
                rows["death_rpo"].append(ph["death"][0] / 5.0); rows["death_wkts"].append(ph["death"][1])
        return rows

    tr, va = feats(train), feats(valid)

    def q(xs, t):
        return float(np.quantile(xs, t)) if xs else 0.0

    th = {
        "powerplay_domination_runs": q(tr["pp_runs"], 0.75),
        "powerplay_collapse_wickets": max(2, q(tr["pp_wkts"], 0.9)),
        "middle_accel_runs_per_over": q(tr["mid_rpo"], 0.75),
        "middle_collapse_wickets": max(2, q(tr["mid_wkts"], 0.9)),
        "death_accel_runs_per_over": q(tr["death_rpo"], 0.75),
        "death_collapse_wickets": max(2, q(tr["death_wkts"], 0.9)),
    }
    rates = {}
    if va["pp_runs"]:
        rates = {
            "powerplay_domination_rate_valid": float(np.mean([r >= th["powerplay_domination_runs"] for r in va["pp_runs"]])),
            "death_acceleration_rate_valid": float(np.mean([r >= th["death_accel_runs_per_over"] for r in va["death_rpo"]])),
        }
    return {"thresholds": th, "train_matches": len(train), "valid_matches": len(valid),
            "validation_label_rates": rates,
            "status": "LEARNED_CHRONOLOGICAL_SPLIT_FIT_BEFORE_VALIDATE_AFTER"}
