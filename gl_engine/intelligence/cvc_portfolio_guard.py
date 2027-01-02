"""Joint C/VC crowding, stale pre-toss ownership, and portfolio anchor guards.

Derived from 18 clean Hero11 Grand League PDFs (4,451,463 real entries), including
SA-W vs IND-W 2nd T20I Rs49 (296,264 parsed) and Rs5 (257,697 parsed):
- 7/18 (38.9%) Rank #1 winners used a Captain with marginal C% >= 10%.
- 6/7 high-C Rank #1 winners paired that captain with VC% <= 6% (5/6 solo clones=1).
- In SA-W vs IND-W 2nd T20I Rs49, M Kapp C (17.50%) x C Tryon VC (1.13%) had only
  716 entries (0.2417%, clones=1 at #1-#3), fewer than N Sharma C x S Verma VC
  (802 entries, 0.2707%). Additive marginal mass (c_pct + vc_pct) misranked them.
- Pre-toss Sel% < 5% on newly-confirmed XI players drifted 55x-92x at lock
  (Sune Luus 0.80% -> 44.30%, Seshnie Naidu 0.15% -> 13.81%).
"""
from __future__ import annotations

import hashlib
import json
from typing import Any, Mapping, Sequence

# Empirical correlation lift P(C, VC) / (P(C) * P(VC)) from SA-W vs IND-W 2nd T20I PDFs
DEFAULT_CORR_LIFT_ANCHOR_LOW_VC = 1.22
DEFAULT_CORR_LIFT_CHALK_CHALK = 1.91
DEFAULT_CORR_LIFT_NEUTRAL = 1.35

SAFE_UNIQUE_JOINT_MAX = 0.005   # <= 0.50% of field (~<=1,500 teams in 300k)
CROWDED_WARN_JOINT_MIN = 0.015  # > 1.50% of field
HARD_AVOID_JOINT_MIN = 0.050    # > 5.00% of field (e.g., chalk x chalk = 15.75%)
STALE_PRETOSS_SEL_MAX_PCT = 5.0
ROLE_ORDER = ("WK", "BAT", "AR", "BOWL")


def _normalize_sel_pct_map(player_sel_map: Mapping[str, float] | None) -> dict[str, float]:
    """Normalize a player ownership map to 0..100 percentages at collection level.

    Never inspects elements individually — a 0.44% player in a percentage map must
    stay 0.44%, NOT be multiplied by 100 into 44.0% chalk.
    """
    if not player_sel_map:
        return {}
    raw = {str(k): float(v) for k, v in player_sel_map.items()}
    scale = 100.0 if (raw and max(raw.values()) <= 1.0) else 1.0
    return {k: v * scale for k, v in raw.items()}

def classify_joint_crowding(joint_prob: float) -> str:
    if joint_prob <= SAFE_UNIQUE_JOINT_MAX:
        return "UNIQUE_LE_0_5PCT"
    if joint_prob < CROWDED_WARN_JOINT_MIN:
        return "MODERATE"
    if joint_prob < HARD_AVOID_JOINT_MIN:
        return "CROWDED_WARN"
    return "HARD_AVOID_GT_5PCT"


def estimate_joint_cvc_probability(
    c_prob: float,
    vc_prob: float,
    *,
    observed_pair_prob: float | None = None,
    corr_lift: float | None = None,
    modeled_pair_prob: float | None = None,
) -> dict[str, Any]:
    """Estimate actual contest share P(C, VC) instead of additive c_prob + vc_prob."""
    c_p = max(0.0, float(c_prob))
    v_p = max(0.0, float(vc_prob))
    if observed_pair_prob is not None and modeled_pair_prob is not None:
        raise ValueError("Supply observed or modeled pair share, not both")
    if observed_pair_prob is not None or modeled_pair_prob is not None:
        jp = min(c_p, v_p, max(0.0, float(observed_pair_prob if observed_pair_prob is not None else modeled_pair_prob)))
        source = "OBSERVED_CONDITIONAL_PAIR" if observed_pair_prob is not None else "MODELED_SELECTION_FIELD_PAIR"
        lift_used = (jp / (c_p * v_p)) if (c_p > 0 and v_p > 0) else None
    else:
        if corr_lift is None:
            if c_p >= 0.12 and v_p >= 0.10:
                lift_used = DEFAULT_CORR_LIFT_CHALK_CHALK
            elif (c_p >= 0.10 and v_p <= 0.06) or (v_p >= 0.10 and c_p <= 0.06):
                lift_used = DEFAULT_CORR_LIFT_ANCHOR_LOW_VC
            else:
                lift_used = DEFAULT_CORR_LIFT_NEUTRAL
        else:
            lift_used = float(corr_lift)
        jp = min(c_p, v_p, c_p * v_p * lift_used)
        source = "MODELLED_MULTIPLICATIVE_LIFT"
    return {
        "joint_probability": jp,
        "joint_pct": round(100.0 * jp, 4),
        "additive_mass": c_p + v_p,
        "corr_lift": round(lift_used, 3) if lift_used is not None else None,
        "crowding_tier": classify_joint_crowding(jp),
        "source": source,
    }


def flag_stale_pretoss_ownership(
    players: Sequence[Mapping[str, Any]],
    *,
    max_pretoss_sel_pct: float = STALE_PRETOSS_SEL_MAX_PCT,
    post_toss_confirmed: bool = True,
) -> dict[str, Any]:
    """Flag newly-confirmed XI players whose pre-toss Sel% is dangerously stale.

    Each item expects keys: name, sel_pct, and optional ownership_captured_post_toss (bool)
    and confirmed_xi (bool). Returns flagged players so downstream optimizers do not
    treat them as ultra-differentials (e.g., Sune Luus 0.80% pre-toss -> 44.30% locked).
    """
    flagged = []
    for p in players:
        in_xi = bool(p.get("confirmed_xi", post_toss_confirmed))
        is_fresh = bool(p.get("ownership_captured_post_toss", False))
        sel_pct = float(p.get("sel_pct", 0.0))
        if in_xi and not is_fresh and sel_pct < max_pretoss_sel_pct:
            flagged.append({
                "name": str(p.get("name", "")),
                "pretoss_sel_pct": sel_pct,
                "status": "STALE_PRETOSS_XI_SHOCK",
                "action": "DO_NOT_TREAT_AS_ULTRA_DIFFERENTIAL_RECAPTURE_POST_TOSS_SEL",
            })
    return {
        "stale_count": len(flagged),
        "flagged": flagged,
        "safe_for_leverage_labeling": len(flagged) == 0,
        "threshold_sel_pct": max_pretoss_sel_pct,
    }


def audit_portfolio_cvc_anchors(
    teams: Sequence[Mapping[str, Any]],
    top_ceiling_players: Sequence[str],
    vc_ownership_pct: Mapping[str, float],
    c_ownership_pct: Mapping[str, float],
    *,
    min_portfolio_size: int = 3,
    low_partner_max_pct: float = 6.0,
) -> dict[str, Any]:
    """Audit that a >=3-team GL portfolio does not ban elite ceiling anchors from C/VC.

    Requires at least one team pairing a top-2 ceiling anchor (as C or VC) with a
    low-owned ceiling partner (partner C%/VC% <= low_partner_max_pct), matching the
    6/7 high-C Rank #1 winners in our 18-contest (4.45M-team) Hero11 corpus.
    """
    anchors = list(top_ceiling_players)[:2]
    anchor_set = set(anchors)
    n = len(teams)
    anchor_c_teams = []
    anchor_c_low_vc = []
    low_c_anchor_vc = []
    for idx, t in enumerate(teams, 1):
        c = str(t.get("captain", ""))
        v = str(t.get("vc", ""))
        label = str(t.get("label", f"T{idx}"))
        if c in anchor_set:
            anchor_c_teams.append(label)
            if float(vc_ownership_pct.get(v, 100.0)) <= low_partner_max_pct:
                anchor_c_low_vc.append({"team": label, "captain": c, "vc": v, "vc_pct": float(vc_ownership_pct.get(v, 0.0))})
        elif v in anchor_set and float(c_ownership_pct.get(c, 100.0)) <= low_partner_max_pct:
            low_c_anchor_vc.append({"team": label, "captain": c, "vc": v, "c_pct": float(c_ownership_pct.get(c, 0.0))})

    issues = []
    if n >= min_portfolio_size:
        if not anchor_c_teams and not low_c_anchor_vc:
            issues.append("ANCHOR_LOCKOUT_ALL_TEAMS: Top-2 ceiling anchors missing from 100% of C/VC slots.")
        elif not anchor_c_low_vc:
            issues.append(
                f"MISSING_ANCHOR_C_LOW_VC: No team pairs a top-2 anchor ({anchors}) as Captain with VC <= {low_partner_max_pct}%."
            )
    return {
        "portfolio_size": n,
        "top_ceiling_anchors": anchors,
        "anchor_as_captain_teams": anchor_c_teams,
        "anchor_c_low_vc_pairs": anchor_c_low_vc,
        "low_c_anchor_vc_pairs": low_c_anchor_vc,
        "passed": len(issues) == 0,
        "issues": issues,
        "rule_source": "hero11_18_contests_4_45m_teams_2026_12_30",
    }


def format_locked_entry_card(team: Mapping[str, Any]) -> dict[str, Any]:
    """Build exact Hero11 create-order entry card (WK/BAT/AR/BOWL + C/VC + SHA-256).

    Prevents manual copy mistakes like dropping a 90%+ anchor or swapping Captain.
    """
    label = str(team.get("label", "TEAM"))
    captain = str(team["captain"])
    vc = str(team["vc"])
    roster = list(team["players"])
    if len(roster) != 11:
        raise ValueError(f"Team {label} must have exactly 11 players, got {len(roster)}")
    if captain == vc or captain not in roster or vc not in roster:
        raise ValueError(f"Team {label} C/VC ({captain}/{vc}) must be distinct players in the XI")

    by_role: dict[str, list[str]] = {r: [] for r in ROLE_ORDER}
    roles_map = team.get("roles_map") or {}
    for name in roster:
        role = str(roles_map.get(name, "AR")).upper()
        if role not in by_role:
            role = "AR"
        tag = f"{name} (C)" if name == captain else (f"{name} (VC)" if name == vc else name)
        by_role[role].append(tag)
    for r in ROLE_ORDER:
        by_role[r].sort()

    canonical = json.dumps({"label": label, "captain": captain, "vc": vc, "players": sorted(roster)}, sort_keys=True)
    digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    lines = [f"[{label}] C: {captain} | VC: {vc} | SHA: {digest}"]
    for r in ROLE_ORDER:
        if by_role[r]:
            lines.append(f"  {r:4s}: " + ", ".join(by_role[r]))
    return {
        "label": label,
        "captain": captain,
        "vc": vc,
        "by_role": by_role,
        "sha16": digest,
        "text": "\n".join(lines),
    }


import math
from pathlib import Path

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"
_DUP_V3_CACHE: dict[str, Any] | None = None
_RANK_V4_CACHE: dict[str, Any] | None = None


def load_duplication_model_v3() -> dict[str, Any]:
    """Load packaged 21-contest (4.92M real teams) Hero11 duplication model v3."""
    global _DUP_V3_CACHE
    if _DUP_V3_CACHE is None:
        _DUP_V3_CACHE = json.loads((_DATA_DIR / "duplication_model_v3.json").read_text(encoding="utf-8"))
    return _DUP_V3_CACHE


def load_rank1_calibrator_v4() -> dict[str, Any]:
    """Load packaged 21-contest Hero11 ranking-score calibrator (NOT base-rate probabilities; use calibrated_rank_probabilities)."""
    global _RANK_V4_CACHE
    if _RANK_V4_CACHE is None:
        _RANK_V4_CACHE = json.loads((_DATA_DIR / "rank1_ev_calibrator_v4.json").read_text(encoding="utf-8"))
    return _RANK_V4_CACHE


def score_team_duplication_v3(
    c_prob: float,
    vc_prob: float,
    avg_sel: float,
    sub20_count: int,
    sub10_count: int,
    chalk70_count: int,
    spots: int,
    *,
    observed_pair_prob: float | None = None,
    modeled_pair_prob: float | None = None,
) -> dict[str, Any]:
    """Score exact team clone probability using fitted 21-contest logistic weights (AUC 0.9111)."""
    model = load_duplication_model_v3()
    fit = model["v3_joint_cvc_fitted"]
    jp_info = estimate_joint_cvc_probability(c_prob, vc_prob, observed_pair_prob=observed_pair_prob, modeled_pair_prob=modeled_pair_prob)
    cp = max(1e-6, float(c_prob))
    vp = max(1e-6, float(vc_prob))
    jp = max(1e-6, jp_info["joint_probability"])
    lift = max(0.05, jp / max(1e-6, cp * vp))
    x = [
        math.log(cp),
        math.log(vp),
        float(avg_sel),
        float(sub20_count),
        float(sub10_count),
        float(chalk70_count),
        math.log10(max(1, int(spots))),
        math.log(jp),
        math.log(lift),
    ]
    means = fit["scaler_mean"]
    stds = fit["scaler_std"]
    coefs = fit["coef"]
    z = float(fit["intercept"]) + sum(
        c * ((xv - mv) / sv if sv > 0 else 0.0) for c, xv, mv, sv in zip(coefs, x, means, stds)
    )
    z = max(-35.0, min(35.0, z))
    prob = 1.0 / (1.0 + math.exp(-z))
    return {
        "clone_probability": round(prob, 4),
        "model_version": model["version"],
        "trained_on_contests": model["trained_on_clean_matches"],
        "total_real_teams": model["total_real_teams"],
        "lomo_auc": fit["lomo_auc_mean"],
        "joint_cvc_crowding": jp_info,
    }


def hero11_contest_models_summary() -> dict[str, Any]:
    """Return compact readiness summary of packaged Hero11 v3/v4 contest models."""
    d3 = load_duplication_model_v3()
    r4 = load_rank1_calibrator_v4()
    return {
        "duplication_model": {
            "version": d3["version"],
            "contests": d3["trained_on_clean_matches"],
            "real_teams": d3["total_real_teams"],
            "lomo_auc": d3["v3_joint_cvc_fitted"]["lomo_auc_mean"],
            "lomo_brier": d3["v3_joint_cvc_fitted"]["lomo_brier_mean"],
        },
        "rank_calibrator": {
            "version": r4["version"],
            "selected_variant": r4.get("selected_production_variant", "v3_marginal_7feat_refit_21contests"),
            "contests": r4["trained_on_clean_matches"],
            "top100_lomo_auc": r4["v3_marginal_baseline"]["lomo_top100_auc"],
            "top10_lomo_auc": r4["v3_marginal_baseline"]["lomo_top10_auc"],
        },
        "phase_calibration_cohorts": sorted(json.loads((Path(__file__).resolve().parent.parent / "data" / "calibrated_phase_priors.json").read_text(encoding="utf-8"))["cohorts"].keys()),
    }


def spot_size_profile(spots: int, *, entry_fee_inr: float | None = None) -> dict[str, Any]:
    """Return a continuously scaled uniqueness/ceiling model for ANY exact contest spot size.

    Scales smoothly in log10(spots) from 100 spots up to 10L (1M), 100L (10M), and beyond,
    so every daily contest size receives distinct tail weight, crowding ceiling, clone band,
    and differential slot budget instead of reusing one frozen MEGA bucket.
    """
    import math
    from statistics import NormalDist

    n_spots = int(spots)
    if n_spots < 100:
        raise ValueError("spots must be >= 100")
    tail_p = max(1e-8, min(0.1, 10.0 / n_spots))
    z_tail = round(NormalDist().inv_cdf(1.0 - tail_p), 4)
    log_ratio = math.log10(n_spots / 50_000.0)

    # Smooth power-law & log-linear curves anchored on 21 observed Hero11 contests (100k-593k)
    # while scaling monotonically through 10L (1,000,000) and 100L (10,000,000)+.
    # Widened empirical P10-P90 bands (140 Top-10 BBL winners across 14+ PDFs + Jan 02 THU vs SCO).
    max_joint_cvc = round(max(0.008, min(0.060, 0.032 * ((50_000.0 / n_spots) ** 0.22))), 5)
    # max_clone_prob is a soft warning threshold only (never a hard veto in select_spot_portfolio).
    max_clone_prob = round(max(0.08, min(0.65, 0.45 - 0.15 * log_ratio)), 4)
    avg_sel_low = round(max(24.0, min(38.0, 34.0 - 6.0 * log_ratio)), 1)
    avg_sel_band = (avg_sel_low, 68.0)
    max_sub20 = int(max(3, min(7, 3 + math.ceil(1.8 * max(0.0, log_ratio)))))
    max_sub10 = 1 if n_spots <= 50_000 else (2 if n_spots <= 2_000_000 else 3)
    min_chalk70 = 1
    ceiling_quantile = round(1.0 - max(0.0001, min(0.10, 500.0 / n_spots)), 5)

    if n_spots <= 50_000:
        tier, ceiling_key = "SMALL_MID", "p90"
    elif n_spots <= 200_000:
        tier, ceiling_key = "MEGA_100K", "p95"
    elif n_spots <= 1_000_000:
        tier, ceiling_key = "SUPER_MEGA_200K_PLUS", "p98"
    else:
        tier, ceiling_key = "ULTRA_MEGA_10L_PLUS", "max"

    return {
        "tier": tier,
        "spot_scaling_mode": "CONTINUOUS_LOG_SCALE",
        "spots": n_spots,
        "entry_fee_inr": float(entry_fee_inr) if entry_fee_inr is not None else None,
        "z_tail": z_tail,
        "top10_target_prob": round(tail_p, 8),
        "ceiling_quantile": ceiling_quantile,
        "expected_entries_per_cvc_at_cap": int(round(n_spots * max_joint_cvc)),
        "avg_sel_band": avg_sel_band,
        "max_sub10": max_sub10,
        "max_sub20": max_sub20,
        "min_chalk70": min_chalk70,
        "credit_sweet_spot": (84.0, 90.0),
        "max_joint_cvc": max_joint_cvc,
        "max_clone_prob": max_clone_prob,
        "ceiling_key": ceiling_key,
    }


def audit_captain_overs(
    captain: str,
    role: str,
    expected_overs: float | None,
    *,
    min_bowler_overs: float = 2.8,
    batting_slot: int | None = None,
    is_batting_allrounder: bool = False,
) -> dict[str, Any]:
    """Block captaining a pure tail-end bowler not projected for >= 2.8 overs.

    Exempts bowling all-rounders (``is_batting_allrounder=True`` or ``batting_slot <= 6``)
    so platforms tagging a #5/#6 batting AR as ``BOWL`` (e.g. Chris Green, 44+1/19=126 pts
    and 5/7 THU vs SCO top winners) are not falsely banned from captaincy.
    """
    r = str(role or "").upper()
    effective_ar = is_batting_allrounder or (batting_slot is not None and int(batting_slot) <= 6)
    if r == "BOWL" and not effective_ar and expected_overs is not None and float(expected_overs) < min_bowler_overs:
        return {
            "passed": False,
            "captain": str(captain),
            "role": r,
            "expected_overs": float(expected_overs),
            "reason": f"BOWLER_CAPTAIN_LOW_OVERS: {captain} projected {float(expected_overs):.1f} ov < {min_bowler_overs:.1f}",
        }
    return {
        "passed": True,
        "captain": str(captain),
        "role": r,
        "expected_overs": float(expected_overs) if expected_overs is not None else None,
        "reason": None,
    }


def _pdf_cvc_alignment(
    c_pct_val: float,
    vc_pct_val: float,
    avg_sel_pct: float,
    captain_sel_pct: float | None,
    *,
    prefer_c_ge_vc: bool = True,
) -> tuple[float, dict[str, Any]]:
    """Compute shared PDF alignment adjustment and audit dict (single source of truth)."""
    from .ceiling_ranker import chalk_balance_adjustment

    c_ge_vc = c_pct_val >= vc_pct_val
    dog_captain = bool(captain_sel_pct is not None and captain_sel_pct < 20.0)
    chalk_pen = chalk_balance_adjustment(avg_sel_pct)
    # Removed rigid +12 chalk bonus / -18 dog-captain penalty that forced 5/5 chalk captains
    # in THU vs SCO (2027-01-02); keep only gentle chalk balance cap (66.8% P90) + soft tiebreak.
    chalk_pen = chalk_balance_adjustment(avg_sel_pct, target_cap_pct=66.8)
    pdf_adj = chalk_pen + (3.0 if (prefer_c_ge_vc and c_ge_vc) else 0.0)
    return pdf_adj, {
        "c_ge_vc": c_ge_vc,
        "captain_sel_pct": round(captain_sel_pct, 2) if captain_sel_pct is not None else None,
        "dog_captain": dog_captain,
        "chalk_penalty": chalk_pen,
        "score_adjustment": pdf_adj,
    }


def select_spot_portfolio(
    candidates: Sequence[Mapping[str, Any]],
    spots: int,
    *,
    portfolio_size: int = 5,
    entry_fee_inr: float | None = None,
    expected_overs: Mapping[str, float] | None = None,
    roles_map: Mapping[str, str] | None = None,
    team_map: Mapping[str, str] | None = None,
    target_cutoff: float | None = None,
    min_bowler_captain_overs: float = 2.8,
    enforce_chalk_floor: bool = False,
    require_bowl_or_ar_cvc: bool = False,
    max_player_exposure: float = 0.80,
    player_sel_map: Mapping[str, float] | None = None,
    prefer_c_ge_vc: bool = True,
    clone_penalty_weight: float = 0.05,
) -> dict[str, Any]:
    """Select a Best-of-N portfolio tuned to a specific contest spot size.

    Ranks by tail ceiling (z_tail from exact spot count + ceiling quantile + P(>=cutoff))
    softened by a duplication_v3 EV divisor 1/(1+clone_prob) rather than a hard clone veto,
    enforces empirical Top-10 bands + player exposure cap, blocks low-over pure-bowler
    captains, and enforces unique captains/C-VC pairs.
    """
    if not (0.0 < float(max_player_exposure) <= 1.0):
        raise ValueError("max_player_exposure must be in (0.0, 1.0]")
    prof = spot_size_profile(spots, entry_fee_inr=entry_fee_inr)
    z_tail = prof["z_tail"]
    ck = prof["ceiling_key"]
    ov_map = expected_overs or {}
    rmap = roles_map or {}

    scored: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []

    for idx, c in enumerate(candidates):
        captain = str(c["captain"])
        vc = str(c["vc"])
        label = str(c.get("label", f"CAND_{idx + 1}"))
        c_role = str(c.get("captain_role") or rmap.get(captain, "AR")).upper()
        ov_check = audit_captain_overs(
            captain,
            c_role,
            ov_map.get(captain),
            min_bowler_overs=min_bowler_captain_overs,
            batting_slot=c.get("captain_batting_slot"),
            is_batting_allrounder=bool(c.get("captain_is_batting_allrounder", False)),
        )
        reasons: list[str] = []
        if not ov_check["passed"]:
            reasons.append(str(ov_check["reason"]))

        sub10 = int(c.get("sub10_count", 0))
        sub20 = int(c.get("sub20_count", 0))
        avg_sel_raw = float(c.get("avg_sel_pct", 55.0))
        avg_sel = avg_sel_raw / 100.0 if avg_sel_raw > 1.0 else avg_sel_raw
        c_pct_val = float(c.get("c_pct", 0.0))
        vc_pct_val = float(c.get("vc_pct", 0.0))
        c_prob = c_pct_val / 100.0
        vc_prob = vc_pct_val / 100.0
        chalk70 = int(c.get("chalk70_count", 0))
        is_most_cloned = bool(c.get("is_most_cloned_cvc", False))
        # Determine same-team vs cross-team C/VC without ever forcing same-team
        same_team_cvc: bool | None = c.get("same_team_cvc")
        if same_team_cvc is None and team_map and captain in team_map and vc in team_map:
            same_team_cvc = str(team_map[captain]) == str(team_map[vc])
        v_role = str(c.get("vc_role") or rmap.get(vc, "")).upper()

        dup_info = score_team_duplication_v3(
            c_prob, vc_prob, avg_sel, sub20, sub10, chalk70, prof["spots"],
            observed_pair_prob=c.get("observed_pair_prob"),
            modeled_pair_prob=c.get("modeled_pair_prob"),
        )
        clone_prob = dup_info["clone_probability"]
        joint_prob = dup_info["joint_cvc_crowding"]["joint_probability"]
        bp = audit_rank1_blueprint(
            {
                "c_pct": c_pct_val, "vc_pct": vc_pct_val,
                "avg_sel_pct": avg_sel * 100.0,
                "sub20_count": sub20, "sub10_count": sub10, "chalk70_count": chalk70,
            },
            is_most_cloned_cvc=is_most_cloned,
            avg_sel_band=prof["avg_sel_band"],
            max_sub20=prof["max_sub20"],
            max_sub10=prof["max_sub10"],
            min_chalk70=prof["min_chalk70"],
        )

        # Proven across 14 full BBL PDFs (2.42M teams) + STR vs STA: 15/15 avoided #1 cloned & double-chalk C>=10/VC>6
        if is_most_cloned:
            reasons.append("MOST_CLONED_CVC_TRAP")
        if c_pct_val >= 10.0 and vc_pct_val > 6.0:
            reasons.append(f"HIGH_C_NEEDS_LOW_VC:C={c_pct_val:.1f}% VC={vc_pct_val:.1f}%>6.0%")
        if require_bowl_or_ar_cvc and c_role not in ("BOWL", "AR"):
            if not v_role:
                reasons.append(f"VC_ROLE_MISSING_FOR_BOWL_AR_CHECK:{c_role}+UNKNOWN")
            elif v_role not in ("BOWL", "AR"):
                reasons.append(f"NO_BOWL_AR_IN_CVC:{c_role}+{v_role}")
        if enforce_chalk_floor and chalk70 < prof["min_chalk70"]:
            reasons.append(f"CHALK_CORE_TOO_LOW:{chalk70}<{prof['min_chalk70']}")
        if sub10 > prof["max_sub10"]:
            reasons.append(f"SUB10_EXCEEDED:{sub10}>{prof['max_sub10']}")
        if sub20 > prof["max_sub20"]:
            reasons.append(f"SUB20_EXCEEDED:{sub20}>{prof['max_sub20']}")
        if joint_prob > prof["max_joint_cvc"]:
            reasons.append(f"JOINT_CVC_EXCEEDED:{joint_prob:.4f}>{prof['max_joint_cvc']:.4f}")
        # clone_prob is soft-penalized via EV divisor below; never hard-kills solo R1s (14/15 were solo)
        clone_warning = clone_prob > prof["max_clone_prob"]

        cr_val = c.get("credits")
        cr_lo, cr_hi = prof["credit_sweet_spot"]
        in_cr_sweet = (cr_lo <= float(cr_val) <= cr_hi) if cr_val is not None else None
        mean_pts = float(c.get("mean", 0.0))
        std_pts = max(0.0, float(c.get("std", 0.0)))
        ceil_pts = float(c.get(ck) or c.get("p95") or c.get("p90") or c.get("max") or mean_pts)
        max_pts = float(c.get("max") or ceil_pts)
        tail_score = float(c.get("joint_tail_score")) if c.get("joint_tail_score") is not None else (mean_pts + z_tail * std_pts)
        p_hit = float(c.get("p_above_cutoff", 0.0)) if target_cutoff is not None else 0.0
        _norm_sel = _normalize_sel_pct_map(player_sel_map)
        c_sel_pct = _norm_sel.get(captain)
        pdf_adj, pdf_align = _pdf_cvc_alignment(
            c_pct_val, vc_pct_val, avg_sel * 100.0, c_sel_pct, prefer_c_ge_vc=prefer_c_ge_vc,
        )
        # Calibrated tie-breaker divisor 1 / (1 + 0.05 * P(clone)) proven across 15 blind BBL matches
        # (+26.7 T1 avg pts vs alpha=1.0, which over-penalized strong studs like Haris Rauf in favor of weak low-owned picks).
        ev_divisor = 1.0 + max(0.0, float(clone_penalty_weight)) * max(0.0, clone_prob)
        rank_score = round(
            (
                0.55 * tail_score + 0.35 * ceil_pts + 0.10 * max_pts
                + 200.0 * p_hit
                + 25.0 * bp["passed_count"]
                + (15.0 if in_cr_sweet else 0.0)
                + pdf_adj
            ) / ev_divisor,
            3,
        )

        item = {
            **dict(c),
            "label": label,
            "spot_tier": prof["tier"],
            "spot_rank_score": rank_score,
            "tail_score_used": round(tail_score, 2),
            "ceiling_key_used": ck,
            "ceiling_pts_used": round(ceil_pts, 2),
            "v3_clone_prob": clone_prob,
            "clone_warning": clone_warning,
            "ev_divisor": round(ev_divisor, 4),
            "joint_cvc_prob": round(joint_prob, 5),
            "same_team_cvc": same_team_cvc,
            "blueprint_score": bp["score"],
            "blueprint_failed_rules": bp["failed_rules"],
            "credits_sweet_spot": in_cr_sweet,
            "captain_overs_check": ov_check,
            "pdf_cvc_alignment": pdf_align,
        }
        if reasons:
            item["rejected_reasons"] = reasons
            rejected.append(item)
        else:
            scored.append(item)

    scored.sort(key=lambda x: -x["spot_rank_score"])
    chosen: list[dict[str, Any]] = []
    used_pairs: set[tuple[str, str]] = set()
    used_captains: set[str] = set()
    # Never lock 100% same-team or 100% cross-team C/VC when both exist (53.1% of BBL Top-10 are cross-team)
    has_same = any(x.get("same_team_cvc") is True for x in scored)
    has_cross = any(x.get("same_team_cvc") is False for x in scored)
    max_per_rel = (portfolio_size - max(1, portfolio_size // 3)) if (portfolio_size >= 3 and has_same and has_cross) else portfolio_size

    # Cap single-player portfolio concentration so one volatile bust (e.g. Maxwell 4 pts in 5/5) cannot wipe all entries
    cap_per_player = max(1, int(portfolio_size * float(max_player_exposure) + 1e-9)) if portfolio_size >= 3 else portfolio_size
    player_counts: dict[str, int] = {}

    def _try_fill(respect_mix: bool, respect_exposure: bool) -> None:
        for item in scored:
            if len(chosen) >= portfolio_size:
                break
            pair = (str(item["captain"]), str(item["vc"]))
            cap = str(item["captain"])
            if pair in used_pairs or cap in used_captains:
                continue
            if respect_mix and item.get("same_team_cvc") is not None:
                rel = bool(item["same_team_cvc"])
                if sum(1 for x in chosen if x.get("same_team_cvc") is rel) >= max_per_rel:
                    continue
            roster = [str(p) for p in (item.get("players") or ())]
            if respect_exposure and roster and any(player_counts.get(pl, 0) >= cap_per_player for pl in roster):
                continue
            chosen.append(item)
            used_pairs.add(pair)
            used_captains.add(cap)
            for pl in set(roster):
                player_counts[pl] = player_counts.get(pl, 0) + 1

    _try_fill(respect_mix=True, respect_exposure=True)
    if len(chosen) < portfolio_size:
        _try_fill(respect_mix=False, respect_exposure=True)
    exposure_relaxed = False
    if len(chosen) < portfolio_size:
        before = len(chosen)
        _try_fill(respect_mix=False, respect_exposure=False)
        exposure_relaxed = len(chosen) > before

    same_cnt = sum(1 for x in chosen if x.get("same_team_cvc") is True)
    cross_cnt = sum(1 for x in chosen if x.get("same_team_cvc") is False)
    max_exp = (max(player_counts.values()) / len(chosen)) if (chosen and player_counts) else None
    return {
        "spot_profile": prof,
        "target_cutoff": target_cutoff,
        "portfolio_size_requested": portfolio_size,
        "same_team_cvc_count": same_cnt,
        "cross_team_cvc_count": cross_cnt,
        "max_player_exposure": float(max_player_exposure),
        "exposure_cap_per_player": cap_per_player,
        "exposure_cap_relaxed": exposure_relaxed,
        "max_observed_player_exposure": round(max_exp, 3) if max_exp is not None else None,
        "player_exposure_counts": dict(sorted(player_counts.items(), key=lambda kv: (-kv[1], kv[0]))) if player_counts else {},
        "selected": chosen,
        "rejected_count": len(rejected),
        "rejected": rejected[:10],
    }


def audit_rank1_blueprint(
    team: Mapping[str, Any],
    *,
    is_most_cloned_cvc: bool = False,
    expected_clones: float | None = None,
    avg_sel_band: tuple[float, float] = (32.0, 68.0),
    vc_leverage_max_pct: float = 6.0,
    max_sub20: int = 4,
    max_sub10: int = 2,
    min_chalk70: int = 1,
) -> dict[str, Any]:
    """Score a team 0-6/6 against the 6 empirical Hero11 Rank #1 rules (18 PDFs, 4.45M rows).

    Used both pre-lock (checklist) and post-match (track which rules held vs drifted).
    """
    c_pct = float(team.get("c_pct", 0.0))
    vc_pct = float(team.get("vc_pct", 0.0))
    avg_sel = float(team.get("avg_sel_pct", 0.0))
    sub20 = int(team.get("sub20_count", 0))
    sub10 = int(team.get("sub10_count", 0))
    chalk70 = int(team.get("chalk70_count", 0))
    jp = estimate_joint_cvc_probability(c_pct / 100.0, vc_pct / 100.0)["joint_probability"]

    checks = {
        "not_most_cloned_cvc": not bool(is_most_cloned_cvc),
        "unique_joint_cvc_le_0_5pct": jp <= SAFE_UNIQUE_JOINT_MAX,
        "vc_leverage_le_6pct": vc_pct <= vc_leverage_max_pct,
        "avg_sel_in_core_band": avg_sel_band[0] <= avg_sel <= avg_sel_band[1],
        "chalk_core_retained": chalk70 >= min_chalk70,
        "surgical_differentials": (sub20 <= max_sub20 and sub10 <= max_sub10),
    }
    passed = sum(1 for v in checks.values() if v)
    return {
        "score": f"{passed}/6",
        "passed_count": passed,
        "total_rules": 6,
        "checks": checks,
        "failed_rules": [k for k, v in checks.items() if not v],
        "joint_cvc_pct": round(100.0 * jp, 4),
        "expected_clones": expected_clones,
        "source": "emp18_4_45m_real_hero11_teams_2026_12_30",
    }


def audit_problem_constraints(
    *,
    hard_same_team_cvc: bool = False,
    hard_h2h_xi_veto: bool = False,
    hard_cap_low_owned_bowler_cvc: bool = False,
    rank_by_raw_mean: bool = False,
    max_sub10_per_team: int = 1,
    active_hard_vetoes: int = 0,
) -> dict[str, Any]:
    """Executable Fischbach & Walsh (Cell, 2024) guard: catch brittle or multi-miracle rule sets pre-lock."""
    flags: list[str] = []
    if hard_same_team_cvc:
        flags.append("BRITTLE_SAME_TEAM_LOCK: 6/13 BBL R1 & 68/128 Top-10 were cross-team")
    if hard_h2h_xi_veto:
        flags.append("BRITTLE_H2H_VETO: small-sample H2H dropped 6/10 SA-W 3rd T20I Top-10 XIs")
    if hard_cap_low_owned_bowler_cvc:
        flags.append("BRITTLE_BOWLER_CAP: excluded Tumi Sekhukhune (162 pts, 6/10 Top-10 C/VC)")
    if rank_by_raw_mean:
        flags.append("WRONG_OPTIMIZATION_FUNCTION: raw mean ranked all 10 SA-W Top-10 teams below T1/T2")
    if max_sub10_per_team >= 3:
        flags.append(f"MULTI_MIRACLE_RISK: max_sub10={max_sub10_per_team} drifts into Bottom 25%")
    hard_count = sum(
        [hard_same_team_cvc, hard_h2h_xi_veto, hard_cap_low_owned_bowler_cvc]
    ) + int(active_hard_vetoes)
    if hard_count >= 2:
        flags.append(f"OVER_CONSTRAINED_BRITTLE: {hard_count} ad-hoc hard constraints active (Parameter Paradox)")
    return {
        "passed": len(flags) == 0,
        "status": "OK" if not flags else "BLOCKED",
        "hard_constraint_count": hard_count,
        "flags": flags,
        "source": "scientific_problem_selection_fischbach_walsh_2024",
    }


def build_core_rotation_portfolio(
    core_xi: Sequence[str],
    cvc_candidates: Sequence[Mapping[str, Any]],
    spots: int,
    *,
    portfolio_size: int = 5,
    entry_fee_inr: float | None = None,
    player_sel_map: Mapping[str, float] | None = None,
    roles_map: Mapping[str, str] | None = None,
    team_map: Mapping[str, str] | None = None,
    expected_overs: Mapping[str, float] | None = None,
    min_bowler_captain_overs: float = 2.8,
    clone_penalty_weight: float = 0.05,
    max_captain_repeats: int = 2,
    ensure_anchor_slot: bool = True,
) -> dict[str, Any]:
    """Generate a core-locked multi-entry C/VC rotation portfolio.

    Reflects the 16-PDF finding that 12/16 (75%) Rank #1 winners came from
    Team #2..#15 (rotating C/VC over a thesis core, placing sub-20% dogs in XI
    slots instead of defaulting them to C/VC).
    """
    xi = [str(p) for p in core_xi]
    if len(xi) != 11 or len(set(xi)) != 11:
        raise ValueError("core_xi must contain exactly 11 unique player IDs/names")
    xi_set = set(xi)

    _norm_sel_all = _normalize_sel_pct_map(player_sel_map)
    sel_pcts: dict[str, float] = {p: _norm_sel_all[p] for p in xi if p in _norm_sel_all}
    avg_sel_pct = (sum(sel_pcts.values()) / len(sel_pcts)) if len(sel_pcts) == 11 else 55.0
    sub20_players = [p for p in xi if sel_pcts.get(p, 100.0) < 20.0]
    sub10_players = [p for p in xi if sel_pcts.get(p, 100.0) < 10.0]
    chalk70_count = sum(1 for p in xi if sel_pcts.get(p, 0.0) >= 70.0)

    prof = spot_size_profile(spots, entry_fee_inr=entry_fee_inr)
    enriched: list[dict[str, Any]] = []
    rejected: list[dict[str, Any]] = []
    ov_map = expected_overs or {}
    rmap = roles_map or {}

    for idx, c in enumerate(cvc_candidates):
        captain = str(c["captain"])
        vc = str(c["vc"])
        if captain == vc or captain not in xi_set or vc not in xi_set:
            rejected.append({"captain": captain, "vc": vc, "rejected_reasons": ["CVC_NOT_IN_CORE_XI"]})
            continue
        c_role = str(c.get("captain_role") or rmap.get(captain, "AR")).upper()
        ov_check = audit_captain_overs(
            captain, c_role, ov_map.get(captain),
            min_bowler_overs=min_bowler_captain_overs,
            batting_slot=c.get("captain_batting_slot"),
            is_batting_allrounder=bool(c.get("captain_is_batting_allrounder", False)),
        )
        reasons: list[str] = []
        if not ov_check["passed"]:
            reasons.append(str(ov_check["reason"]))
        if bool(c.get("is_most_cloned_cvc", False)):
            reasons.append("MOST_CLONED_CVC_TRAP")
        c_pct_val = float(c.get("c_pct", 0.0))
        vc_pct_val = float(c.get("vc_pct", 0.0))
        if c_pct_val >= 10.0 and vc_pct_val > 6.0:
            reasons.append(f"HIGH_C_NEEDS_LOW_VC:C={c_pct_val:.1f}% VC={vc_pct_val:.1f}%>6.0%")
        if reasons:
            rejected.append({"captain": captain, "vc": vc, "rejected_reasons": reasons})
            continue

        dup_info = score_team_duplication_v3(
            c_pct_val / 100.0,
            vc_pct_val / 100.0,
            avg_sel_pct / 100.0,
            len(sub20_players),
            len(sub10_players),
            chalk70_count,
            prof["spots"],
            observed_pair_prob=c.get("observed_pair_prob"),
            modeled_pair_prob=c.get("modeled_pair_prob"),
        )
        clone_prob = dup_info["clone_probability"]
        mean_pts = float(c.get("mean", 0.0))
        std_pts = max(0.0, float(c.get("std", 0.0)))
        ceil_pts = float(c.get(prof["ceiling_key"]) or c.get("p95") or c.get("p90") or c.get("max") or mean_pts)
        max_pts = float(c.get("max") or ceil_pts)
        tail_score = mean_pts + prof["z_tail"] * std_pts

        pdf_adj, pdf_align = _pdf_cvc_alignment(
            c_pct_val, vc_pct_val, avg_sel_pct, sel_pcts.get(captain),
        )
        ev_divisor = 1.0 + max(0.0, float(clone_penalty_weight)) * max(0.0, clone_prob)
        rank_score = round((0.55 * tail_score + 0.35 * ceil_pts + 0.10 * max_pts + pdf_adj) / ev_divisor, 3)

        enriched.append({
            **dict(c),
            "label": str(c.get("label", f"ROT_{idx + 1}_{captain}_{vc}")),
            "players": list(xi),
            "avg_sel_pct": round(avg_sel_pct, 2),
            "sub20_count": len(sub20_players),
            "sub10_count": len(sub10_players),
            "chalk70_count": chalk70_count,
            "v3_clone_prob": clone_prob,
            "joint_cvc_prob": round(dup_info["joint_cvc_crowding"]["joint_probability"], 5),
            "same_team_cvc": (
                str(team_map[captain]) == str(team_map[vc])
                if (team_map and captain in team_map and vc in team_map)
                else c.get("same_team_cvc")
            ),
            "rotation_rank_score": rank_score,
            "pdf_cvc_alignment": pdf_align,
        })

    enriched.sort(key=lambda x: -x["rotation_rank_score"])
    chosen: list[dict[str, Any]] = []
    used_pairs: set[tuple[str, str]] = set()
    captain_counts: dict[str, int] = {}
    cap_limit = max(1, int(max_captain_repeats))

    # Reserve 1 anchor slot for the best High-C (>=10%) x Low-VC (<=6%) pair (e.g. Rs49 #1
    # Karthikjay D Sams 24.74% x L Ferguson 3.38%, and 6/7 high-C PDF Rank #1 winners).
    if ensure_anchor_slot and portfolio_size >= 3:
        for item in enriched:
            if float(item.get("c_pct", 0.0)) >= 10.0 and float(item.get("vc_pct", 100.0)) <= 6.0:
                c_nm = str(item["captain"])
                chosen.append(item)
                used_pairs.add((c_nm, str(item["vc"])))
                captain_counts[c_nm] = 1
                break

    for item in enriched:
        if len(chosen) >= portfolio_size:
            break
        c_nm = str(item["captain"])
        pair = (c_nm, str(item["vc"]))
        if pair in used_pairs:
            continue
        if captain_counts.get(c_nm, 0) >= cap_limit:
            continue
        chosen.append(item)
        used_pairs.add(pair)
        captain_counts[c_nm] = captain_counts.get(c_nm, 0) + 1

    return {
        "mode": "CORE_LOCKED_CVC_ROTATION",
        "spot_profile": prof,
        "core_xi": xi,
        "core_avg_sel_pct": round(avg_sel_pct, 2),
        "xi_dogs_sub20": sub20_players,
        "chalk70_count": chalk70_count,
        "portfolio_size_requested": portfolio_size,
        "selected": chosen,
        "rejected_count": len(rejected),
        "rejected": rejected[:10],
    }


def compare_contest_top10_ranks(
    contests: Sequence[Mapping[str, Any]],
) -> list[dict[str, Any]]:
    """Rank contests strictly by exact Rank 1..10 prizes and spot count (no percentages)."""
    out: list[dict[str, Any]] = []
    for idx, c in enumerate(contests):
        entry = float(c["entry_fee_inr"])
        spots = int(c["spots"])
        if entry <= 0 or spots < 10:
            raise ValueError("entry_fee_inr must be > 0 and spots must be >= 10")
        prizes_raw = c.get("rank_1_to_10_prizes_inr")
        if prizes_raw is None or len(prizes_raw) != 10:
            raise ValueError("rank_1_to_10_prizes_inr must contain exact prizes for Ranks 1..10")
        prizes = [float(v) for v in prizes_raw]
        r1_prize = prizes[0]
        r10_prize = prizes[9]
        top10_total = sum(prizes)
        r10_multiple = round(r10_prize / entry, 2)
        top10_avg_multiple = round((top10_total / 10.0) / entry, 2)
        out.append({
            **dict(c),
            "label": str(c.get("label", f"CONTEST_{idx + 1}")),
            "target_ranks": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
            "spots": spots,
            "rank_1_prize_inr": r1_prize,
            "rank_10_prize_inr": r10_prize,
            "rank_1_to_10_total_inr": round(top10_total, 2),
            "rank_10_multiple": r10_multiple,
            "rank_1_to_10_avg_multiple": top10_avg_multiple,
            "rank_1_to_10_odds_ratio": f"10 in {spots:,}",
        })
    # Higher average Rank 1..10 payout multiple per fewer competing spots first.
    out.sort(key=lambda x: (-(x["rank_1_to_10_avg_multiple"] / max(1, x["spots"])), x["spots"]))
    return out
def calibrated_rank_probabilities(
    c_prob: float,
    vc_prob: float,
    avg_sel: float,
    sub20_count: int,
    spots: int,
) -> dict[str, Any]:
    """Return base-rate calibrated historical rank probabilities from the full 4.96M-row CDF.

    Uses ``opponent_rank_calibration.historical_cdf`` (full observed population with
    zero case-control downsampling), eliminating the 90x-390x inflation produced when
    reading raw case-control logistic outputs from ``rank1_ev_calibrator_v4`` as odds.
    """
    from .opponent_rank_calibration import artifact as _rank_artifact, cutoffs as _rank_cutoffs, historical_cdf as _hist_cdf

    n_spots = int(spots)
    if n_spots < 1:
        raise ValueError("spots must be >= 1")
    model = _rank_artifact()
    limits = _rank_cutoffs(n_spots, model)
    raw = _hist_cdf(
        float(c_prob),
        float(vc_prob),
        float(avg_sel),
        int(sub20_count),
        n_spots,
        model=model,
    )
    tiers = ("rank1", "top5", "top10", "top100", "top003pct", "top1pct")
    probs: dict[str, float | None] = {}
    base_rates: dict[str, float] = {}
    lifts: dict[str, float | None] = {}
    for tier in tiers:
        base = float(limits[tier]) / float(n_spots)
        base_rates[tier] = base
        val = raw.get(tier)
        if val is None:
            probs[tier] = None
            lifts[tier] = None
        else:
            import numpy as _np; p = float(_np.asarray(val).item())
            probs[tier] = p
            lifts[tier] = round(p / max(base, 1e-12), 4)
    return {
        "schema": "disha.calibrated-rank-probabilities.v1",
        "spots": n_spots,
        "cutoffs": {t: int(limits[t]) for t in tiers},
        "probabilities": probs,
        "base_rates": base_rates,
        "lift_vs_uniform": lifts,
        "source_contests": int(model["contests"]),
        "source_clean_rows": int(model["clean_rows"]),
        "scope": "FULL_HISTORICAL_OBSERVED_OWNERSHIP_OPPONENT_RANK_CDF",
        "prospective_rank_probability_calibrated": False,
    }


def build_prelock_probability_record(
    *,
    match_id: str,
    match_date: str,
    contest_spots: int,
    captain: str,
    vc: str,
    players: Sequence[str],
    c_prob: float,
    vc_prob: float,
    avg_sel: float,
    sub20_count: int,
    sub10_count: int = 0,
    chalk70_count: int = 0,
    captured_at_utc: str | None = None,
    lock_at_utc: str | None = None,
    entry_fee_inr: float | None = None,
) -> dict[str, Any]:
    """Build an immutable, base-rate calibrated pre-lock forecast record for prospective audits.

    Ensures every frozen pre-lock snapshot logs genuine base-rate probabilities
    (``rank1_prob``, ``top5_prob``, ``top10_prob``, ``top100_prob``) and a SHA-256
    digest so future post-match reconciliation can run real Brier/log-loss gates.
    """
    from datetime import datetime, timezone

    xi = list(players)
    if len(xi) != 11 or len(set(xi)) != 11:
        raise ValueError("players must contain 11 unique names/IDs")
    if captain not in xi or vc not in xi or captain == vc:
        raise ValueError("captain and vc must be two distinct members of players")
    ts = captured_at_utc or datetime.now(timezone.utc).isoformat()
    cal = calibrated_rank_probabilities(c_prob, vc_prob, avg_sel, sub20_count, contest_spots)
    dup = score_team_duplication_v3(
        c_prob, vc_prob, avg_sel, sub20_count, sub10_count, chalk70_count, contest_spots
    )
    payload: dict[str, Any] = {
        "schema": "disha.prelock-probability-record.v1",
        "match_id": str(match_id),
        "match_date": str(match_date),
        "captured_at_utc": ts,
        "lock_at_utc": lock_at_utc,
        "contest_spots": int(contest_spots),
        "entry_fee_inr": entry_fee_inr,
        "captain": captain,
        "vc": vc,
        "players": xi,
        "features": {
            "c_prob": float(c_prob),
            "vc_prob": float(vc_prob),
            "avg_sel": float(avg_sel),
            "sub20_count": int(sub20_count),
            "sub10_count": int(sub10_count),
            "chalk70_count": int(chalk70_count),
        },
        "rank1_prob": cal["probabilities"]["rank1"],
        "top5_prob": cal["probabilities"]["top5"],
        "top10_prob": cal["probabilities"]["top10"],
        "top100_prob": cal["probabilities"]["top100"],
        "base_rate_rank1": cal["base_rates"]["rank1"],
        "base_rate_top5": cal["base_rates"]["top5"],
        "base_rate_top10": cal["base_rates"]["top10"],
        "base_rate_top100": cal["base_rates"]["top100"],
        "lift_vs_uniform": cal["lift_vs_uniform"],
        "duplication_clone_prob_v3": dup["clone_probability"],
        "probability_source": "hero11_full_opponent_rank_4_96m_cdf",
        "prospective_rank_probability_calibrated": False,
    }
    digest = hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    payload["forecast_sha256"] = digest
    return payload
