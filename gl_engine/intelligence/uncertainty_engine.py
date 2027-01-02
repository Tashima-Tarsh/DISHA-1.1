"""Market-unpriced uncertainty & surprise engine for Grand League Rank 1..10.

Targets the exact failure mode proved across the 2027-01-01 HEA vs HUR exam
(HD Weibgen 1.55% C -> 138 pts, CA Vidler 4.31% VC -> 111 pts), 2027-01-02
THU vs SCO (C Green 4.16% C -> 126 pts, T Sangha 0.58% VC -> 111 pts), and the
15-match BBL audit (4/15 R1 C/VC were low-history players):
  1. Measures upside tail (``P99 - Mean``), not just career mean.
  2. Widens upper/lower tail variance (Student-t multiplier) for low-history
     players WITHOUT distorting their mean.
  3. Detects post-toss ``PROMOTED_ROLE`` triggers (low-owned ``#1-#4`` batters
     or ``#5-#6`` bowling all-rounders).
  4. Expands base simulations into a 4-script game-state mixture:
     40% Normal / 25% Collapse / 20% Flat Chase / 15% Low-Scorer.
"""
from __future__ import annotations

import math
from typing import Any, Mapping, Sequence

import numpy as np

# Fixed mixture weights (sum == 1.0)
SCRIPT_WEIGHTS: dict[str, float] = {
    "NORMAL": 0.40,
    "COLLAPSE": 0.25,
    "FLAT_CHASE": 0.20,
    "LOW_SCORER": 0.15,
}


def low_history_tail_multiplier(historical_matches: int | None) -> float:
    """Return a dispersion multiplier >= 1.0 for low-history players (mean unchanged)."""
    if historical_matches is None:
        return 1.0
    n = max(0, int(historical_matches))
    if n >= 15:
        return 1.0
    if n >= 10:
        return 1.12
    if n >= 5:
        return 1.25
    return 1.45  # <5 matches (e.g., young debutant / cold-start pacer)


def detect_promoted_role(
    role: str,
    sel_pct: float,
    batting_slot: int | None,
    *,
    is_batting_allrounder: bool = False,
) -> tuple[bool, float, str | None]:
    """Identify market-unpriced post-toss role promotions (returns flag, boost, tag)."""
    r = str(role).upper()
    s = float(sel_pct)
    if s >= 35.0:
        return False, 1.0, None
    # Young / low-owned batter promoted to Top 4
    if batting_slot is not None and 1 <= int(batting_slot) <= 4 and r in ("BAT", "WK", "AR"):
        boost = 1.40 if s < 15.0 else 1.22
        return True, boost, f"TOP_ORDER_SLOT_{int(batting_slot)}_LOW_OWNED"
    # Bowling all-rounder tagged BOWL (e.g., Chris Green at #5/#6) or AR batting <= 6
    if (r == "BOWL" and ((batting_slot is not None and 1 <= int(batting_slot) <= 6) or is_batting_allrounder)):
        return True, 1.30, "BOWLING_AR_BAT_TOP6"
    # Low-owned attacking spinner / death bowler in a low-ownership pocket
    if r == "BOWL" and s < 15.0:
        return True, 1.18, "LOW_OWNED_STRIKE_BOWLER"
    return False, 1.0, None


def compute_uncertainty_profiles(
    samples: np.ndarray,
    *,
    names: Sequence[str],
    roles: Sequence[str],
    sel_pcts: Sequence[float],
    historical_matches: Sequence[int | None] | None = None,
    batting_slots: Sequence[int | None] | None = None,
    batting_allrounder_mask: Sequence[bool] | None = None,
) -> list[dict[str, Any]]:
    """Rank players by market-unpriced upside (``Surprise Score``)."""
    S = np.asarray(samples, dtype=float)
    if S.ndim != 2:
        raise ValueError("samples must be a 2D array (n_sims, n_players)")
    n_players = S.shape[1]
    if not (len(names) == len(roles) == len(sel_pcts) == n_players):
        raise ValueError("names, roles, sel_pcts must match samples columns")
    raw_sel = [float(v) for v in sel_pcts]
    scale = 100.0 if (raw_sel and max(raw_sel) <= 1.0) else 1.0
    norm_sel = [v * scale for v in raw_sel]

    hist_seq = historical_matches if historical_matches is not None else [None] * n_players
    slot_seq = batting_slots if batting_slots is not None else [None] * n_players
    ar_seq = batting_allrounder_mask if batting_allrounder_mask is not None else [False] * n_players

    profiles: list[dict[str, Any]] = []
    for j in range(n_players):
        col = S[:, j]
        mu = float(col.mean())
        std = float(col.std(ddof=1)) if len(col) > 1 else 0.0
        p50, p90, p95, p99 = [float(q) for q in np.quantile(col, [0.50, 0.90, 0.95, 0.99])]
        tail_mult = low_history_tail_multiplier(hist_seq[j])
        # Expand upper tail around mean ONLY (mean stays untouched!)
        p95_adj = mu + (p95 - mu) * tail_mult
        p99_adj = mu + (p99 - mu) * tail_mult
        upside = max(0.0, p99_adj - mu)
        promoted, promo_boost, promo_tag = detect_promoted_role(
            roles[j], norm_sel[j], slot_seq[j], is_batting_allrounder=bool(ar_seq[j])
        )
        # Surprise Score rewards fat upside & role promotion relative to crowd ownership
        denom = math.sqrt(max(norm_sel[j], 2.0))
        surprise_score = (upside * promo_boost) / denom
        profiles.append({
            "index": j,
            "name": str(names[j]),
            "role": str(roles[j]).upper(),
            "sel_pct": round(norm_sel[j], 2),
            "historical_matches": hist_seq[j],
            "batting_slot": slot_seq[j],
            "mean": round(mu, 2),
            "std": round(std, 2),
            "p50": round(p50, 2),
            "p90": round(p90, 2),
            "p95_adj": round(p95_adj, 2),
            "p99_adj": round(p99_adj, 2),
            "tail_multiplier": round(tail_mult, 2),
            "promoted_role": bool(promoted),
            "promotion_boost": round(promo_boost, 2),
            "uncertainty_tag": promo_tag or ("LOW_HISTORY_FAT_TAIL" if tail_mult > 1.0 else "STANDARD"),
            "surprise_score": round(surprise_score, 2),
        })
    profiles.sort(key=lambda r: -r["surprise_score"])
    return profiles


def simulate_four_script_mixture(
    base_samples: np.ndarray,
    *,
    roles: Sequence[str],
    batting_slots: Sequence[int | None] | None = None,
    historical_matches: Sequence[int | None] | None = None,
    seed: int = 20270102,
) -> dict[str, Any]:
    """Transform base simulations into a deterministic 4-script game-state mixture.

    Scripts: 40% NORMAL, 25% COLLAPSE (bowlers + #5-#6 ARs boom),
    20% FLAT_CHASE (top-order #1-#3 boom), 15% LOW_SCORER (bowlers + WKs boom).
    Applies optional low-history fat-tail noise with zero mean shift.
    """
    S = np.asarray(base_samples, dtype=float)
    if S.ndim != 2:
        raise ValueError("base_samples must be 2D (n_sims, n_players)")
    n_sims, n_players = S.shape
    if len(roles) != n_players:
        raise ValueError("roles length must match base_samples columns")
    slot_seq = batting_slots if batting_slots is not None else [None] * n_players
    hist_seq = historical_matches if historical_matches is not None else [None] * n_players

    rng = np.random.default_rng(int(seed))
    out = S.copy()
    labels: list[str] = []

    roles_up = [str(r).upper() for r in roles]
    is_bowl = np.array([r == "BOWL" for r in roles_up], dtype=bool)
    is_wk = np.array([r == "WK" for r in roles_up], dtype=bool)
    is_ar = np.array([r == "AR" for r in roles_up], dtype=bool)
    is_top3 = np.array([(s is not None and 1 <= int(s) <= 3) for s in slot_seq], dtype=bool)
    is_mid = np.array([(s is not None and 4 <= int(s) <= 6) for s in slot_seq], dtype=bool)

    script_names = list(SCRIPT_WEIGHTS.keys())
    probs = [SCRIPT_WEIGHTS[k] for k in script_names]
    assigned = rng.choice(script_names, size=n_sims, p=probs)

    for i, sc in enumerate(assigned):
        labels.append(str(sc))
        if sc == "COLLAPSE":
            out[i, is_bowl] *= 1.30
            out[i, is_ar | is_mid] *= 1.18
            out[i, is_top3] *= 0.65
        elif sc == "FLAT_CHASE":
            out[i, is_top3] *= 1.38
            out[i, is_bowl] *= 0.72
        elif sc == "LOW_SCORER":
            out[i, is_bowl | is_wk] *= 1.25
            out[i, is_top3] *= 0.75

    # Low-history Student-t (df=4) zero-mean fat-tail shock
    for j in range(n_players):
        mult = low_history_tail_multiplier(hist_seq[j])
        if mult > 1.0:
            col_std = float(S[:, j].std(ddof=1)) if n_sims > 1 else 0.0
            if col_std > 0:
                shock = rng.standard_t(df=4, size=n_sims) * (col_std * 0.25 * (mult - 1.0))
                shock -= shock.mean()  # strictly mean-preserving!
                out[:, j] = np.clip(out[:, j] + shock, -10.0, None)

    counts = {k: labels.count(k) for k in script_names}
    return {
        "samples": out,
        "script_counts": counts,
        "script_weights_target": dict(SCRIPT_WEIGHTS),
    }


def select_surprise_slots(
    profiles: Sequence[Mapping[str, Any]],
    *,
    top_k: int = 2,
    max_sel_pct: float = 35.0,
    min_p95_adj: float = 70.0,
) -> list[dict[str, Any]]:
    """Return top ``top_k`` market-unpriced surprise candidates with real ceiling."""
    eligible = [
        dict(p) for p in profiles
        if float(p["sel_pct"]) <= float(max_sel_pct) and float(p["p95_adj"]) >= float(min_p95_adj)
    ]
    eligible.sort(key=lambda p: -float(p["surprise_score"]))
    return eligible[: max(0, int(top_k))]
