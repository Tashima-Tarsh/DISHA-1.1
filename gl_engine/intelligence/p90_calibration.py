"""Held-out calibration of simulated fantasy P90 (Signal-and-Noise fix).

Chronological: simulator (fixed-prior, no delivery model) predicts per-player
point quantiles for the LATEST matches; actual points are scored from the real
scorecards with the same official scorer. Reports coverage@50/80/90/95 and
mean absolute calibration error. This calibrates the simulator prior only -
a trained delivery model must re-run this before any P90 claim is trusted.
"""
from collections import defaultdict
import numpy as np

CREDITED = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}


def actual_match_stats(doc):
    """Per-player merged match stats from a Cricsheet doc (simulator shape)."""
    stats = {}
    def S(pid):
        return stats.setdefault(pid, {"runs": 0, "balls": 0, "fours": 0, "sixes": 0, "out": False,
                                      "wickets": 0, "bowled_lbw": 0, "overs": 0, "legal_balls": 0,
                                      "conceded": 0, "dots": 0, "maidens": 0, "catches": 0,
                                      "stumpings": 0, "run_outs_direct": 0, "run_outs_indirect": 0})
    for inn in doc.get("innings", []):
        for over in inn.get("overs", []):
            ov_runs = ov_legal = 0
            bowlers = set()
            for d in over.get("deliveries", []):
                bat, bowl = S(d["batter"]), S(d["bowler"])
                bowlers.add(d["bowler"])
                r = d.get("runs", {})
                legal = not (d.get("extras", {}).get("wides") or d.get("extras", {}).get("noballs"))
                bat["runs"] += r.get("batter", 0)
                if legal:
                    bat["balls"] += 1; bowl["legal_balls"] += 1; ov_legal += 1
                if r.get("batter") == 4: bat["fours"] += 1
                if r.get("batter") == 6: bat["sixes"] += 1
                bowl["conceded"] += r.get("total", 0); ov_runs += r.get("total", 0)
                if legal and r.get("total", 0) == 0: bowl["dots"] += 1
                for w in d.get("wickets", []):
                    S(w["player_out"])["out"] = True
                    if w.get("kind") in CREDITED:
                        bowl["wickets"] += 1
                    if w.get("kind") in ("bowled", "lbw"):
                        bowl["bowled_lbw"] += 1
                    for f in w.get("fielders", []) or []:
                        fid = f.get("name") or f.get("id")
                        if not fid: continue
                        fs = S(fid)
                        if w.get("kind") in ("caught", "caught and bowled"): fs["catches"] += 1
                        elif w.get("kind") == "stumped": fs["stumpings"] += 1
                        elif w.get("kind") == "run out": fs["run_outs_indirect"] += 1
            for b in bowlers:
                bs = S(b)
                bs["overs"] = bs["legal_balls"] // 6 + (bs["legal_balls"] % 6) / 10
                if ov_legal == 6 and ov_runs == 0: bs["maidens"] += 1
    return stats


def calibration_report(predicted, actual):
    """predicted: {player: {q50,q80,q90,q95}}, actual: {player: points}."""
    rows = []
    for pid, qs in predicted.items():
        if pid not in actual: continue
        a = float(actual[pid])
        rows.append({f"cov@{int(q*100)}": bool(a <= qs[q]) for q in (0.5, 0.8, 0.9, 0.95)} | {"player": pid})
    if not rows: return {"n": 0, "status": "NO_OVERLAP"}
    out = {"n": len(rows)}
    err = 0.0
    for q, key in ((0.5, "cov@50"), (0.8, "cov@80"), (0.9, "cov@90"), (0.95, "cov@95")):
        cov = float(np.mean([r[key] for r in rows]))
        out[key] = cov; err += abs(cov - q)
    out["mean_abs_calibration_error"] = err / 4
    out["status"] = "CALIBRATED" if out["mean_abs_calibration_error"] <= 0.07 else "MISCALIBRATED"
    return out


def run_heldout_calibration(documents, *, n_matches=6, n_sims=60, seed=42):
    """Latest n_matches by date are held out; fixed-prior sim predicts them."""
    from ..ball_simulator import BallByBallGenerativeSimulator
    docs = sorted(documents, key=lambda d: (d.get("info", {}).get("dates") or ["9999"])[0])
    held = docs[-n_matches:]
    sim = BallByBallGenerativeSimulator(seed=seed)
    all_pred, all_actual = {}, {}
    for idx, doc in enumerate(held):
        teams = doc["info"]["players"]  # {team: [names]}
        sides = list(teams.items())
        if len(sides) != 2: continue
        (ta, pa), (tb, pb) = sides
        stats = actual_match_stats(doc)
        def xi(names):
            # Scorecards list impact substitutes (12+); simulator requires 11.
            # First 11 listed, guaranteeing >=5 who actually bowled (documented
            # harness heuristic; calibration of the prior, not a forecast).
            picked = list(names[:11])
            bowlers = [n for n in names if stats.get(n, {}).get("legal_balls", 0) > 0]
            missing = [b for b in bowlers if b not in picked]
            for m in missing:
                if sum(1 for n in picked if stats.get(n, {}).get("legal_balls", 0) > 0) >= 5:
                    break
                for i in range(len(picked) - 1, -1, -1):
                    if stats.get(picked[i], {}).get("legal_balls", 0) == 0:
                        picked[i] = m; break
            return picked
        def lineup(names):
            return [{"id": n, "role": "BOWL" if stats.get(n, {}).get("legal_balls", 0) >= 18 else "BAT"} for n in xi(names)]
        def attack(names):
            return [p for p in lineup(names) if stats.get(p["id"], {}).get("legal_balls", 0) > 0] or lineup(names)
        try:
            res = sim.simulate_match_samples(lineup(pa), lineup(pb), n_sims=n_sims,
                                             bowling_attack_a=attack(pa), bowling_attack_b=attack(pb))
        except Exception:
            continue
        samples = res["samples"]; ids = res["player_ids"]
        for j, pid in enumerate(ids):
            st = stats.get(pid, {})
            role = "BOWL" if st.get("legal_balls", 0) >= 18 else "BAT"
            merged = {k: st.get(k, 0) for k in ("runs","balls","fours","sixes","wickets","bowled_lbw","overs","legal_balls","conceded","dots","maidens","catches","stumpings","run_outs_direct","run_outs_indirect")}
            merged["out"] = bool(st.get("out")); merged["role"] = role
            key = f"{idx}:{pid}"
            all_pred[key] = {q: float(np.quantile(samples[:, j], q)) for q in (0.5, 0.8, 0.9, 0.95)}
            all_actual[key] = float(sim.compute_fantasy_points(merged, is_xi=True))
    rep = calibration_report(all_pred, all_actual)
    rep.update({"heldout_matches": len(held), "n_sims_per_match": n_sims,
                "status_detail": "fixed-prior simulator; re-run with trained delivery model before trusting P90"})
    return rep
