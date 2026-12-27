"""Integrated Grand League strategy engine (Items 1-9).

Implements normalized volatility (CV/InterSD), differential trigger flags,
correlated C/VC pair scoring, scenario-quota multi-team portfolio construction
(Core/Rotational/Differential), pre-lock ownership priors, B1-B4 backup selection,
domestic cold-start blending, run-chase specialist splits, and Hero11 Rank-1
rule defaults (emergent 86-96 Cr window, 1-4 WK, 1-8 BAT/AR/BOWL).

All heuristic/uncalibrated estimates explicitly set calibration flags to False
to preserve repository no-fabrication guarantees.
"""
from __future__ import annotations

import itertools
import math
from typing import Any

import numpy as np

ROLES = ("WK", "BAT", "AR", "BOWL")

HERO11_RANK1_RULES: dict[str, Any] = {
    "credit_budget": 100.0,
    "min_credits": 86.0,
    "max_credits": 96.0,
    "max_per_side": 7,
    "role_limits": {
        "WK": (1, 4),
        "BAT": (1, 8),
        "AR": (1, 8),
        "BOWL": (1, 8),
    },
    "captain_multiplier": 2.0,
    "vice_multiplier": 1.5,
    "source": (
        "Hero11 Rank-1 empirical ruleset (11 completed GL contests: "
        "86.0-91.5 Cr emergent range; supports 1-1-7-2, 1-2-5-3, 1-2-3-5, 1-2-4-4)"
    ),
}


def _safe_float(value: Any, default: float = 0.0) -> float:
    try:
        num = float(value)
    except (TypeError, ValueError):
        return default
    return num if math.isfinite(num) else default


# ---------------------------------------------------------------------------
# 1. Normalized Volatility (CV & Ensemble InterSD)
# ---------------------------------------------------------------------------

def player_volatility_metrics(
    samples: np.ndarray,
    ids: list[str],
    ensemble_projections: dict[str, dict[str, float]] | None = None,
) -> dict[str, dict[str, float | None]]:
    """Compute Mean, SD, CV (SD/Mean), P90, P95, and optional ensemble InterSD."""
    arr = np.asarray(samples, dtype=float)
    if arr.ndim != 2 or arr.shape[1] != len(ids):
        raise ValueError("samples must be a 2D array with shape (n_sims, len(ids))")
    if arr.shape[0] < 2:
        raise ValueError("At least 2 simulation rows required for volatility metrics")

    out: dict[str, dict[str, float | None]] = {}
    for col, pid in enumerate(ids):
        vals = arr[:, col]
        mean = float(np.mean(vals))
        sd = float(np.std(vals, ddof=1))
        cv = float(sd / mean) if mean > 1e-9 else 0.0
        p90 = float(np.quantile(vals, 0.90))
        p95 = float(np.quantile(vals, 0.95))
        inter_sd: float | None = None
        if ensemble_projections:
            proj_vals = [
                _safe_float(model_map[pid])
                for model_map in ensemble_projections.values()
                if isinstance(model_map, dict) and pid in model_map
            ]
            if len(proj_vals) >= 2:
                inter_sd = float(np.std(proj_vals, ddof=1))
        out[pid] = {
            "mean": round(mean, 4),
            "sd": round(sd, 4),
            "cv": round(cv, 4),
            "p90": round(p90, 4),
            "p95": round(p95, 4),
            "inter_sd": round(inter_sd, 4) if inter_sd is not None else None,
        }
    return out


# ---------------------------------------------------------------------------
# 2. Differential Trigger Flags
# ---------------------------------------------------------------------------

def differential_triggers(
    row: dict[str, Any],
    *,
    volatility: dict[str, float | None] | None = None,
) -> dict[str, Any]:
    """Identify structured GL differential boost and recency-bias fade flags."""
    ownership = _safe_float(row.get("ownership"), 50.0)
    flags: list[str] = []
    fade_flags: list[str] = []

    current_pos = row.get("batting_position")
    baseline_pos = row.get("baseline_batting_position")
    if current_pos is not None and baseline_pos is not None:
        if _safe_float(current_pos, 99) < _safe_float(baseline_pos, 0):
            flags.append("batting_order_promotion")

    if row.get("new_pp_role") or row.get("new_death_role"):
        flags.append("new_bowling_role")

    if row.get("returning_from_injury") and row.get("confirmed_xi", True):
        flags.append("injury_return")

    if row.get("is_weaker_team") and (
        _safe_float(row.get("expected_overs"), 0.0) >= 3.0
        or _safe_float(current_pos, 99) <= 4
    ):
        flags.append("weaker_team_volume")

    if row.get("domestic_standout") and ownership < 20.0:
        flags.append("domestic_form_breakout")

    if volatility and _safe_float(volatility.get("cv"), 0.0) >= 0.75 and ownership < 20.0:
        flags.append("high_cv_upside_punt")

    if ownership >= 55.0 and (
        bool(row.get("negative_matchup"))
        or bool(row.get("recency_spike_only"))
    ):
        fade_flags.append("recency_bias_fade")

    net_score = len(flags) - len(fade_flags)
    return {
        "boost_flags": flags,
        "fade_flags": fade_flags,
        "net_trigger_score": net_score,
        "is_low_owned_differential": ownership < 15.0 and len(flags) > 0,
    }


# ---------------------------------------------------------------------------
# 3. Correlated C/VC Pair Scoring
# ---------------------------------------------------------------------------

def _pair_archetype(p1: dict[str, Any], p2: dict[str, Any]) -> str:
    same_team = p1.get("team") == p2.get("team")
    roles = {p1.get("role"), p2.get("role")}
    pos1 = _safe_float(p1.get("batting_position"), 99)
    pos2 = _safe_float(p2.get("batting_position"), 99)
    if same_team and pos1 <= 2 and pos2 <= 2:
        return "OPENER_PARTNERS"
    if same_team and "WK" in roles and ("BOWL" in roles or "AR" in roles):
        return "WK_AND_BOWLER_SAME_TEAM"
    if same_team and ("BOWL" in roles and ("BAT" in roles or "AR" in roles)):
        return "BATTER_AND_BOWLER_SAME_TEAM"
    if roles == {"BOWL"}:
        return "STRIKE_BOWLER_STACK"
    if "AR" in roles and ("AR" in roles or "BAT" in roles or "BOWL" in roles):
        return "ALLROUNDER_ANCHOR_PAIR"
    return "CONTRARIAN_DUAL"


def score_correlated_cvc_pairs(
    samples: np.ndarray,
    ids: list[str],
    pool: list[dict[str, Any]],
    lineup_ids: list[str],
    *,
    top_k: int = 5,
    rules: dict | None = None,
    captain_mult: float = 2.0,
    vice_mult: float = 1.5,
) -> list[dict[str, Any]]:
    """Rank C/VC pairs within a lineup by tail score, correlation, and leverage."""
    arr = np.asarray(samples, dtype=float)
    idx_map = {pid: i for i, pid in enumerate(ids)}
    by_id = {p["id"]: p for p in pool}
    results: list[dict[str, Any]] = []

    for c_id, v_id in itertools.permutations(lineup_ids, 2):
        ci, vi = idx_map[c_id], idx_map[v_id]
        pc, pv = by_id[c_id], by_id[v_id]
        if rules and (pc.get("captain_ownership", 0) > rules.get("max_captain_ownership", 100) or
                      pv.get("vice_ownership", 0) > rules.get("max_vice_ownership", 100)):
            continue
        c_vals, v_vals = arr[:, ci], arr[:, vi]
        c_sd, v_sd = float(np.std(c_vals)), float(np.std(v_vals))
        corr = float(np.corrcoef(c_vals, v_vals)[0, 1]) if c_sd > 1e-9 and v_sd > 1e-9 else 0.0
        if not math.isfinite(corr):
            corr = 0.0

        pair_pts = captain_mult * c_vals + vice_mult * v_vals
        pair_p95 = float(np.quantile(pair_pts, 0.95))
        pair_mean = float(np.mean(pair_pts))

        c_own = max(0.01, _safe_float(pc.get("captain_ownership"), _safe_float(pc.get("ownership"), 10.0) * 0.15))
        v_own = max(0.01, _safe_float(pv.get("vice_ownership"), c_own * 0.8))
        combined_pct = (c_own / 100.0) * (v_own / 100.0) * 100.0
        leverage_score = pair_p95 * (1.0 + 0.15 * max(0.0, corr)) / (1.0 + combined_pct)

        results.append({
            "captain_id": c_id,
            "captain_name": pc.get("name", c_id),
            "vice_id": v_id,
            "vice_name": pv.get("name", v_id),
            "archetype": _pair_archetype(pc, pv),
            "correlation": round(corr, 4),
            "pair_mean": round(pair_mean, 2),
            "pair_p95": round(pair_p95, 2),
            "combined_cvc_pct": round(combined_pct, 4),
            "leverage_score": round(leverage_score, 3),
            "calibrated": False,
        })

    results.sort(key=lambda r: (r["leverage_score"], r["pair_p95"]), reverse=True)
    return results[: max(1, top_k)]


# ---------------------------------------------------------------------------
# 4. Scenario-Quota Multi-Team Portfolio (Core / Rotational / Differential)
# ---------------------------------------------------------------------------

def _is_legal_xi(
    players: list[dict[str, Any]],
    *,
    min_credits: float,
    max_credits: float,
    max_per_side: int,
    role_limits: dict[str, tuple[int, int]],
) -> bool:
    if len(players) != 11 or len({p["id"] for p in players}) != 11:
        return False
    creds = sum(_safe_float(p.get("credits"), 8.5) for p in players)
    if creds < min_credits - 1e-8 or creds > max_credits + 1e-8:
        return False
    teams: dict[str, int] = {}
    roles = {r: 0 for r in ROLES}
    for p in players:
        t = str(p.get("team", ""))
        teams[t] = teams.get(t, 0) + 1
        r = str(p.get("role", ""))
        if r not in roles:
            return False
        roles[r] += 1
    if any(cnt > max_per_side for cnt in teams.values()):
        return False
    for r, (lo, hi) in role_limits.items():
        if not (lo <= roles.get(r, 0) <= hi):
            return False
    return True


def _scenario_mask(arr: np.ndarray, scenario: str) -> np.ndarray:
    totals = arr.sum(axis=1)
    if scenario == "HIGH_SCORING":
        thresh = np.quantile(totals, 0.70)
        mask = totals >= thresh
    elif scenario == "LOW_SCORING_GRIND":
        thresh = np.quantile(totals, 0.30)
        mask = totals <= thresh
    elif scenario == "CHASE_HEAVY":
        half = arr.shape[1] // 2
        mask = arr[:, half:].sum(axis=1) >= arr[:, :half].sum(axis=1)
    else:
        mask = np.ones(arr.shape[0], dtype=bool)
    return mask if int(mask.sum()) >= 5 else np.ones(arr.shape[0], dtype=bool)


def build_scenario_portfolio(
    samples: np.ndarray,
    ids: list[str],
    pool: list[dict[str, Any]],
    *,
    scenario_quotas: dict[str, int] | None = None,
    min_credits: float = 86.0,
    max_credits: float = 96.0,
    max_per_side: int = 7,
    role_limits: dict[str, tuple[int, int]] | None = None,
    rules: dict | None = None,
    max_shared: int = 8,
    seed: int = 42,
) -> dict[str, Any]:
    """Build diverse multi-team lineups across game-script quotas with exposure buckets."""
    arr = np.asarray(samples, dtype=float)
    quotas = scenario_quotas or {
        "BALANCED": 1,
        "HIGH_SCORING": 1,
        "LOW_SCORING_GRIND": 1,
        "CHASE_HEAVY": 1,
    }
    limits = role_limits or HERO11_RANK1_RULES["role_limits"]
    rng = np.random.default_rng(seed)
    idx_map = {pid: i for i, pid in enumerate(ids)}
    pool_indices = [idx_map[p["id"]] for p in pool]

    teams: list[dict[str, Any]] = []
    chosen_sets: list[set[str]] = []

    for scenario, count in quotas.items():
        mask = _scenario_mask(arr, scenario)
        sub = arr[mask][:, pool_indices]
        means = sub.mean(axis=0)
        p95s = np.quantile(sub, 0.95, axis=0)
        lev = np.array([max(0.05, (100.0 - _safe_float(p.get("ownership"), 50.0)) / 100.0) for p in pool])
        base_score = means + 0.25 * p95s + 8.0 * lev

        for _ in range(max(0, count)):
            best_xi: list[dict[str, Any]] | None = None
            best_val = -1e18
            for _attempt in range(250):
                noisy = base_score + rng.normal(0.0, max(2.0, float(np.std(base_score)) * 0.45), size=len(pool))
                # Bias toward high-volume AR/BOWL slots (1-2 BAT Rank-1 pattern)
                role_boost = np.array([4.0 if p.get("role") in ("AR", "BOWL") else 0.0 for p in pool])
                order = list(np.argsort(-(noisy + role_boost)))
                pick_idx = []
                t_cnt = {}
                r_cnt = {r: 0 for r in ROLES}
                # First satisfy minimum role requirements
                for r, (lo, _) in limits.items():
                    for idx in order:
                        if len(pick_idx) >= 11 or r_cnt[r] >= lo:
                            break
                        if idx in pick_idx or pool[idx].get("role") != r:
                            continue
                        tm = str(pool[idx].get("team", ""))
                        if t_cnt.get(tm, 0) >= max_per_side:
                            continue
                        pick_idx.append(idx)
                        r_cnt[r] += 1
                        t_cnt[tm] = t_cnt.get(tm, 0) + 1
                # Fill remaining slots respecting max_per_side and role upper bounds
                for idx in order:
                    if len(pick_idx) >= 11:
                        break
                    if idx in pick_idx:
                        continue
                    tm = str(pool[idx].get("team", ""))
                    rl = str(pool[idx].get("role", ""))
                    if t_cnt.get(tm, 0) >= max_per_side or r_cnt.get(rl, 0) >= limits[rl][1]:
                        continue
                    pick_idx.append(idx)
                    r_cnt[rl] = r_cnt.get(rl, 0) + 1
                    t_cnt[tm] = t_cnt.get(tm, 0) + 1
                cand = [pool[i] for i in pick_idx]
                if not _is_legal_xi(cand, min_credits=min_credits, max_credits=max_credits, max_per_side=max_per_side, role_limits=limits):
                    continue
                if rules:
                    from .hidden_gems import _valid_portfolio_xi
                    if not _valid_portfolio_xi(pick_idx, pool, rules):
                        continue
                cand_ids = {p["id"] for p in cand}
                if any(len(cand_ids & prev) > max_shared for prev in chosen_sets):
                    continue
                val = float((means[pick_idx] + 0.25 * p95s[pick_idx]).sum())
                if val > best_val:
                    best_val = val
                    best_xi = cand
            if best_xi is None:
                continue
            xi_ids = [p["id"] for p in best_xi]
            pairs = score_correlated_cvc_pairs(arr, ids, pool, xi_ids, top_k=1, rules=rules)
            if not pairs:
                continue
            cvc = pairs[0]
            chosen_sets.append(set(xi_ids))
            teams.append({
                "scenario": scenario,
                "credits": round(sum(_safe_float(p.get("credits"), 8.5) for p in best_xi), 1),
                "players": xi_ids,
                "captain_id": cvc["captain_id"],
                "vice_id": cvc["vice_id"],
                "cvc_archetype": cvc["archetype"],
                "role_counts": {r: sum(1 for p in best_xi if p.get("role") == r) for r in ROLES},
            })

    total = max(1, len(teams))
    exposure: dict[str, dict[str, Any]] = {}
    for p in pool:
        pid = p["id"]
        cnt = sum(1 for t in teams if pid in t["players"])
        rate = cnt / total
        bucket = "CORE" if rate >= 0.50 else ("ROTATIONAL" if rate >= 0.20 else "DIFFERENTIAL")
        exposure[pid] = {"name": p.get("name", pid), "count": cnt, "exposure": round(rate, 3), "bucket": bucket}

    return {
        "teams": teams,
        "team_count": len(teams),
        "player_exposure": exposure,
        "rank_probability_calibrated": False,
    }


# ---------------------------------------------------------------------------
# 5. Pre-Lock Ownership Estimator (Fallback when live Sel%/VC% missing)
# ---------------------------------------------------------------------------

def estimate_prelock_ownership(pool: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Estimate pre-lock Sel%, C%, VC% from credits/role priors (uncalibrated)."""
    if not pool:
        return []
    raw_weights = []
    for p in pool:
        cr = _safe_float(p.get("credits"), 8.0)
        role_bonus = 1.25 if p.get("role") == "AR" else (1.1 if p.get("role") == "WK" else 1.0)
        raw_weights.append(math.exp((cr - 8.0) * 0.55) * role_bonus)
    w = np.asarray(raw_weights, dtype=float)
    sel = np.clip((w / w.sum()) * 1100.0, 1.0, 98.0)
    cap_w = np.power(sel, 2.0)
    cap = (cap_w / cap_w.sum()) * 100.0
    vc_w = np.power(sel, 1.5)
    vc = (vc_w / vc_w.sum()) * 100.0
    return [
        {
            "id": p["id"],
            "name": p.get("name", p["id"]),
            "ownership_estimated": round(float(sel[i]), 2),
            "captain_pct_estimated": round(float(cap[i]), 2),
            "vice_pct_estimated": round(float(vc[i]), 2),
            "estimated": True,
            "ownership_calibrated": False,
        }
        for i, p in enumerate(pool)
    ]


# ---------------------------------------------------------------------------
# 6. Backup / Substitute Slot Optimizer (B1-B4)
# ---------------------------------------------------------------------------

def select_backups(
    main_lineup_ids: list[str],
    pool: list[dict[str, Any]],
    samples: np.ndarray,
    ids: list[str],
    *,
    count: int = 4,
) -> list[dict[str, Any]]:
    """Select ranked B1-B4 backups maximizing P90 upside & multi-role flexibility."""
    arr = np.asarray(samples, dtype=float)
    idx_map = {pid: i for i, pid in enumerate(ids)}
    main_set = set(main_lineup_ids)
    candidates = [p for p in pool if p["id"] not in main_set]
    scored = []
    for p in candidates:
        vals = arr[:, idx_map[p["id"]]]
        p90 = float(np.quantile(vals, 0.90))
        mean = float(np.mean(vals))
        role_flex = 1.1 if p.get("role") == "AR" else 1.0
        scored.append(((mean + 0.35 * p90) * role_flex, mean, p90, p))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {
            "slot": f"B{i + 1}",
            "id": p["id"],
            "name": p.get("name", p["id"]),
            "role": p.get("role"),
            "credits": p.get("credits"),
            "mean": round(mean, 2),
            "p90": round(p90, 2),
        }
        for i, (_, mean, p90, p) in enumerate(scored[: max(0, count)])
    ]


# ---------------------------------------------------------------------------
# 7. Domestic / Lower-League Cold-Start Prior
# ---------------------------------------------------------------------------

def blend_domestic_prior(
    career_mean: float,
    domestic_stats: dict[str, Any] | None,
    *,
    domestic_weight: float = 0.35,
) -> dict[str, Any]:
    """Blend debutant/low-sample international mean with domestic league form."""
    if not (0.0 <= domestic_weight <= 1.0):
        raise ValueError("domestic_weight must be in [0, 1]")
    base = _safe_float(career_mean, 0.0)
    if not domestic_stats:
        return {"blended_mean": round(base, 2), "prior_type": "INTERNATIONAL_ONLY"}
    dom_avg = _safe_float(domestic_stats.get("fantasy_avg"), base)
    dom_matches = int(_safe_float(domestic_stats.get("matches"), 0))
    eff_w = domestic_weight * min(1.0, dom_matches / 10.0)
    blended = (1.0 - eff_w) * base + eff_w * dom_avg
    return {
        "blended_mean": round(blended, 2),
        "domestic_weight_used": round(eff_w, 3),
        "prior_type": "DOMESTIC_BLEND",
        "calibrated": False,
    }


# ---------------------------------------------------------------------------
# 8. Run-Chase Specialist Split
# ---------------------------------------------------------------------------

def chase_specialist_profile(matches: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute batting-1st vs chasing average, SR, not-out %, and role tag."""
    bf_runs, bf_outs, bf_balls = 0.0, 0, 0
    ch_runs, ch_outs, ch_balls, ch_inns, ch_no = 0.0, 0, 0, 0, 0
    for m in matches:
        runs = _safe_float(m.get("runs"), 0.0)
        balls = int(_safe_float(m.get("balls"), 0))
        not_out = bool(m.get("not_out", False))
        if int(_safe_float(m.get("innings"), 1)) == 2:
            ch_inns += 1
            ch_runs += runs
            ch_balls += balls
            if not_out:
                ch_no += 1
            else:
                ch_outs += 1
        else:
            bf_runs += runs
            bf_balls += balls
            if not not_out:
                bf_outs += 1
    bf_avg = bf_runs / bf_outs if bf_outs > 0 else bf_runs
    ch_avg = ch_runs / ch_outs if ch_outs > 0 else ch_runs
    ch_sr = (ch_runs / ch_balls) * 100.0 if ch_balls > 0 else 0.0
    ch_no_pct = (ch_no / ch_inns) * 100.0 if ch_inns > 0 else 0.0
    edge = ch_avg - bf_avg
    tag = "CHASE_SPECIALIST" if (ch_inns >= 3 and edge >= 8.0) else ("BAT_FIRST_ANCHOR" if edge <= -8.0 else "BALANCED")
    return {
        "bat_first_avg": round(bf_avg, 2),
        "chase_avg": round(ch_avg, 2),
        "chase_sr": round(ch_sr, 2),
        "chase_not_out_pct": round(ch_no_pct, 2),
        "chase_edge": round(edge, 2),
        "tag": tag,
    }


# ---------------------------------------------------------------------------
# 9. Unified End-to-End GL Strategy Integration
# ---------------------------------------------------------------------------

def run_full_gl_strategy(
    samples: np.ndarray,
    ids: list[str],
    pool: list[dict[str, Any]],
    *,
    rules: dict | None = None,
    ensemble_projections: dict[str, dict[str, float]] | None = None,
    scenario_quotas: dict[str, int] | None = None,
    min_credits: float = 86.0,
    max_credits: float = 96.0,
    seed: int = 42,
) -> dict[str, Any]:
    """Run all 9 GL strategy layers together on one 22-player simulation matrix."""
    vol = player_volatility_metrics(samples, ids, ensemble_projections=ensemble_projections)
    triggers = {
        p["id"]: differential_triggers(p, volatility=vol.get(p["id"]))
        for p in pool
    }
    ownership_priors = estimate_prelock_ownership(pool)
    portfolio = build_scenario_portfolio(
        samples,
        ids,
        pool,
        scenario_quotas=scenario_quotas,
        rules=rules,
        max_per_side=(rules or HERO11_RANK1_RULES)["max_per_side"],
        role_limits=(rules or HERO11_RANK1_RULES)["role_limits"],
        min_credits=min_credits,
        max_credits=max_credits,
        seed=seed,
    )
    enriched_teams = []
    for team in portfolio["teams"]:
        cvc_pairs = score_correlated_cvc_pairs(samples, ids, pool, team["players"], top_k=3, rules=rules)
        backups = select_backups(team["players"], pool, samples, ids, count=4)
        enriched_teams.append({**team, "top_cvc_pairs": cvc_pairs, "backups": backups})

    chase_profiles = {
        p["id"]: chase_specialist_profile(p["match_history"])
        for p in pool
        if isinstance(p.get("match_history"), list) and p["match_history"]
    }
    domestic_blends = {
        p["id"]: blend_domestic_prior(vol[p["id"]]["mean"] or 0.0, p.get("domestic_stats"))
        for p in pool
        if isinstance(p.get("domestic_stats"), dict)
    }

    return {
        "rules": rules or HERO11_RANK1_RULES,
        "volatility": vol,
        "differential_triggers": triggers,
        "ownership_priors": ownership_priors,
        "portfolio": {**portfolio, "teams": enriched_teams},
        "chase_profiles": chase_profiles,
        "domestic_blends": domestic_blends,
        "rank_probability_calibrated": False,
        "ownership_calibrated": False,
    }
