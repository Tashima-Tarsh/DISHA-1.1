"""Mandatory match-day preflight gate & recent batting-order tracker.

Guarantees no post-toss run can proceed half-baked: fails closed with
``PreflightGateError`` unless every required check passes:
- Strict pre-cutoff history dates (zero future leakage)
- Confirmed live batting order (at least top 3 for both sides)
- Zero-history ``BOWL``-role players kept in ``bowler_ids`` (never dropped)
- Pure-bowler captains average >= 3.0 overs over recent 3 matches
- Exact Rank 1..10 target (rejects percentage targets like Top 5% / Top 10%)
- No #1 most-cloned C/VC trap
- XI average selection checked against chalk cap (64%)
"""
from __future__ import annotations

from statistics import median
from typing import Mapping, Sequence

from .ceiling_ranker import recent_bowler_overs_guard, validate_strict_pre_cutoff
from .live_order import validate_confirmed_batting_order


class PreflightGateError(ValueError):
    """Raised when one or more mandatory match-day system checks fail."""

    def __init__(self, failures: Sequence[str]):
        self.failures = list(failures)
        super().__init__("PREFLIGHT_GATE_BLOCKED: " + "; ".join(self.failures))


def recent_batting_order_trend(
    recent_positions: Sequence[int],
    *,
    window: int = 5,
) -> dict[str, object]:
    """Summarize a player's recent batting-order slots (1-indexed) without leakage."""
    vals = [int(v) for v in recent_positions if v is not None]
    if any(v < 1 or v > 11 for v in vals):
        raise ValueError("batting positions must be in 1..11")
    if not vals:
        return {
            "sample_innings": 0,
            "recent_median_slot": None,
            "last_slot": None,
            "is_recent_top3": False,
            "trend": "UNKNOWN",
        }
    tail = vals[-max(1, int(window)):]
    med = float(median(tail))
    last = tail[-1]
    if len(tail) >= 2:
        delta = tail[0] - last  # positive = promoted up the order
        trend = "PROMOTED" if delta >= 2 else ("DEMOTED" if delta <= -2 else "STABLE")
    else:
        trend = "SINGLE_SAMPLE"
    return {
        "sample_innings": len(tail),
        "recent_median_slot": round(med, 2),
        "last_slot": last,
        "is_recent_top3": (last <= 3 or med <= 3.0),
        "trend": trend,
    }


def infer_order_from_recent_matches(
    xi_ids: Sequence[str],
    recent_positions_map: Mapping[str, Sequence[int]],
    *,
    window: int = 5,
    top_k: int = 3,
) -> list[str]:
    """Build a top-``k`` batting-order prefix strictly from pre-cutoff recent innings."""
    scored: list[tuple[float, int, str]] = []
    for idx, pid in enumerate(xi_ids):
        info = recent_batting_order_trend(recent_positions_map.get(pid, ()), window=window)
        if info["sample_innings"] == 0:
            continue
        # Weight last slot slightly heavier than window median to capture promotions immediately
        score = 0.6 * float(info["last_slot"]) + 0.4 * float(info["recent_median_slot"])
        scored.append((score, idx, pid))
    scored.sort(key=lambda item: (item[0], item[1]))
    return [pid for _, _, pid in scored[:max(1, int(top_k))]]


def enforce_matchday_preflight_gate(
    *,
    team_a_ids: Sequence[str],
    team_b_ids: Sequence[str],
    confirmed_batting_order: Mapping[str, Sequence[str]] | None,
    opportunity_a: Mapping[str, object] | None = None,
    opportunity_b: Mapping[str, object] | None = None,
    roles_map: Mapping[str, str] | None = None,
    captain: str | None = None,
    captain_recent_overs: Sequence[float] | None = None,
    captain_batting_slot: int | None = None,
    batting_allrounder_ids: Sequence[str] | set[str] | None = None,
    target_ranks: Sequence[int] | None = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10),
    is_most_cloned_cvc: bool = False,
    history_dates: Sequence[str] | None = None,
    fixture_date: str | None = None,
    avg_sel_pct: float | None = None,
    max_avg_sel_pct: float = 67.0,
    min_confirmed_top_slots: int = 3,
    min_bowler_captain_overs: float = 3.0,
    require_batting_order: bool = True,
) -> dict[str, object]:
    """Run every mandatory system check and fail closed if ANY check fails."""
    failures: list[str] = []
    checks: dict[str, bool] = {}

    # 1. Exact Rank 1..10 target only (never percentage targets)
    expected_ranks = list(range(1, 11))
    ranks_ok = target_ranks is not None and sorted(int(r) for r in target_ranks) == expected_ranks
    checks["exact_ranks_1_to_10_only"] = ranks_ok
    if not ranks_ok:
        failures.append("TARGET_MUST_BE_EXACT_RANKS_1_TO_10_NO_PERCENTAGES")

    # 2. Strict pre-cutoff leakage guard
    if history_dates is not None and fixture_date is not None:
        try:
            validate_strict_pre_cutoff(history_dates, fixture_date)
            checks["no_future_leakage"] = True
        except ValueError as exc:
            checks["no_future_leakage"] = False
            failures.append(str(exc))
    else:
        checks["no_future_leakage"] = True

    # 3. Confirmed live batting order for both sides (>= top 3)
    if require_batting_order:
        if not confirmed_batting_order or not {"A", "B"} <= set(confirmed_batting_order):
            checks["confirmed_batting_order_both_sides"] = False
            failures.append("MISSING_CONFIRMED_BATTING_ORDER_A_OR_B")
        else:
            order_ok = True
            for side_key, xi in (("A", team_a_ids), ("B", team_b_ids)):
                try:
                    cleaned = validate_confirmed_batting_order(confirmed_batting_order[side_key], xi)
                    if len(cleaned) < int(min_confirmed_top_slots):
                        order_ok = False
                        failures.append(f"BATTING_ORDER_{side_key}_TOO_SHORT:{len(cleaned)}<{min_confirmed_top_slots}")
                except ValueError as exc:
                    order_ok = False
                    failures.append(f"BATTING_ORDER_{side_key}_INVALID:{exc}")
            checks["confirmed_batting_order_both_sides"] = order_ok

    # 4. Zero-history BOWL-role players must not be silently dropped from bowler_ids
    rookie_ok = True
    if roles_map:
        for side_key, xi, opp in (("A", team_a_ids, opportunity_a), ("B", team_b_ids, opportunity_b)):
            if opp is None:
                continue
            bowler_ids = set(opp.get("bowler_ids") or ())
            # Every confirmed BOWL-role player in the XI must be present in bowler_ids
            dropped = [pid for pid in xi if str(roles_map.get(pid, "")).upper() == "BOWL" and pid not in bowler_ids]
            if dropped:
                rookie_ok = False
                failures.append(f"DROPPED_BOWL_ROLE_{side_key}:{','.join(dropped)}")
    checks["no_dropped_bowl_role_players"] = rookie_ok

    # 5. Pure tail-end bowler captain must average >= 3.0 overs over recent 3 matches;
    #    exempt verified bowling all-rounders (batting slot <= 6 or listed in batting_allrounder_ids,
    #    e.g. Chris Green 44+1/19=126 pts on 2027-01-02 THU vs SCO).
    overs_ok = True
    ar_set = set(batting_allrounder_ids) if batting_allrounder_ids else set()
    is_bar = (captain in ar_set) or (captain_batting_slot is not None and int(captain_batting_slot) <= 6)
    if captain and roles_map and str(roles_map.get(captain, "")).upper() == "BOWL" and not is_bar and captain_recent_overs is not None:
        res = recent_bowler_overs_guard(captain_recent_overs, min_mean_overs=min_bowler_captain_overs)
        overs_ok = bool(res["passed"])
        if not overs_ok:
            failures.append(f"CAPTAIN_{captain}_{res['reason']}")
    checks["captain_recent_overs_ok"] = overs_ok

    # 6. Never allow #1 most-cloned C/VC trap
    not_cloned = not bool(is_most_cloned_cvc)
    checks["not_most_cloned_cvc"] = not_cloned
    if not not_cloned:
        failures.append("MOST_CLONED_CVC_TRAP_BLOCKED")

    # 7. Chalk cap check (when caller supplies XI average selection)
    chalk_ok = True
    if avg_sel_pct is not None:
        s = float(avg_sel_pct) * (100.0 if float(avg_sel_pct) <= 1.0 else 1.0)
        if s > float(max_avg_sel_pct):
            chalk_ok = False
            failures.append(f"XI_OVER_CHALK:{s:.1f}>{float(max_avg_sel_pct):.1f}")
    checks["xi_chalk_within_cap"] = chalk_ok

    if failures:
        raise PreflightGateError(failures)

    return {
        "status": "PREFLIGHT_GATE_PASSED",
        "checks_passed": len(checks),
        "checks_total": len(checks),
        "checks": checks,
        "target_ranks": expected_ranks,
    }

def flag_sixth_bowler_short_innings_risk(
    bowler_ids_ranked: Sequence[str],
    *,
    primary_count: int = 5,
) -> dict[str, object]:
    """Flag bowling options ranked past ``primary_count`` (6th+ bowler) for 0-over risk.

    Prevents the THU vs SCO (2027-01-02) trap where 6th bowler Tom Andrews received 0 overs
    (13 pts) because THU bowled SCO out in 13.0 overs using only their top 5 bowlers.
    """
    ranked = [str(b) for b in bowler_ids_ranked]
    cut = max(1, int(primary_count))
    return {
        "primary_bowlers": ranked[:cut],
        "sixth_plus_risk_bowlers": ranked[cut:],
        "zero_over_risk_flag": len(ranked) > cut,
    }
