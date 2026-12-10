"""
XIthSense integration for DISHA 1.1 (MIT licensed upstream).

Adapts XIthSense algorithms into the DISHA GL engine:
- PuLP ILP team optimizer (with local search fallback)
- Captain/VC selection engine (best/safe/risk)
- Mode-specific objective scoring (safe / grand_league / aggressive / small_league)
- Differential bonus and ownership estimation heuristic
- Dream11 fantasy points calculator
- Ensemble scoring (ML + human rules + form + live)

Adapted to DISHA's existing architecture:
- Uses DISHA Player models and S3 warehouse
- Extends (does not replace) the existing OR-Tools CP-SAT optimizer
- Preserves provenance tracking
- No fabrication: missing data reported as unavailable

Upstream source: https://github.com/vincenzo-afk/xithsense (MIT License)
Local source: D:\\Downloads\\xithsense-main.zip
"""

from __future__ import annotations

import logging
import random
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from .models import Player
from .s3_warehouse import get_s3_warehouse, S3CricketWarehouse
from .provenance import unverified_provenance

logger = logging.getLogger(__name__)


# =========================================================================
# XIthSense OptPlayer adapter — DISHA Player -> XIthSense OptPlayer
# =========================================================================

@dataclass
class XSOptPlayer:
    """XIthSense-style optimizer player with DISHA provenance."""
    player_id: str
    full_name: str
    role: str                  # WK | BAT | AR | BOWL
    credits: float
    team: str
    predicted_fp: float
    ceiling: float
    floor: float
    fp_std: float = 0.0
    fp_avg_5: float = 0.0
    fp_avg_10: float = 0.0
    consistency: float = 1.0
    ownership: float = 50.0
    confidence: int = 50
    ensemble_score: float = 50.0
    is_differential: bool = False
    score: float = 0.0
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_disha_player(cls, p: Player, predicted_fp: float = 0.0,
                          ceiling: float = 0.0, floor: float = 0.0,
                          ownership: float = 50.0, confidence: int = 50) -> "XSOptPlayer":
        return cls(
            player_id=p.id,
            full_name=p.name,
            role=p.role.value if hasattr(p.role, "value") else str(p.role),
            credits=float(p.credits),
            team=p.team,
            predicted_fp=predicted_fp,
            ceiling=ceiling or predicted_fp * 1.5,
            floor=floor or predicted_fp * 0.5,
            ownership=ownership,
            confidence=confidence,
        )


# =========================================================================
# XIthSense Scoring Engine (adapted from optimizer/scoring.py)
# =========================================================================

XS_MODES = ("safe", "grand_league", "aggressive", "small_league")


def xs_differential_bonus(ownership_pct: float) -> float:
    """XIthSense differential bonus heuristic (MVP ownership estimation)."""
    if ownership_pct < 5:
        return 20.0
    if ownership_pct < 10:
        return 12.0
    if ownership_pct < 20:
        return 6.0
    return 0.0


def xs_score_for_mode(players: List[XSOptPlayer], mode: str) -> None:
    """Set `p.score` in place for the requested team mode (XIthSense formulas)."""
    if mode == "safe":
        ranked = sorted(players, key=lambda p: p.consistency)
        top15 = {p.player_id for p in ranked[:15]}
        for p in players:
            p.score = p.predicted_fp - 0.3 * p.fp_std + (5.0 if p.player_id in top15 else 0.0)
    elif mode == "grand_league":
        for p in players:
            p.score = 0.6 * p.ceiling + 0.4 * p.predicted_fp + xs_differential_bonus(p.ownership)
    elif mode == "aggressive":
        for p in players:
            p.score = p.ceiling
    elif mode == "small_league":
        for p in players:
            p.score = 0.5 * p.predicted_fp + 0.35 * p.ceiling + 0.5 * xs_differential_bonus(p.ownership)
    else:
        raise ValueError(f"unknown mode {mode}")


def xs_estimate_ownership(scores: List[float], roles: List[str], knockout: bool = False) -> List[float]:
    """XIthSense ownership estimation: rank-based power curve with boosts."""
    n = len(scores)
    if n == 0:
        return []
    mx = max(scores) or 1.0
    order = sorted(scores, reverse=True)
    out = []
    for s, role in zip(scores, roles):
        rank = order.index(s) + 1
        rank_pct = rank / n
        own = (1 - rank_pct) ** 1.8 * 85 + 2.0
        if role == "WK" and rank <= 3:
            own *= 1.4
        if s / mx > 0.95:
            own = min(own * 1.3, 90)
        if knockout:
            own *= 0.85
        out.append(round(max(0.5, min(95.0, own)), 1))
    return out


# =========================================================================
# XIthSense Dream11 Constraints (adapted from optimizer/constraints.py)
# =========================================================================

XS_ROLES = ("WK", "BAT", "AR", "BOWL")
XS_ROLE_MIN = {"WK": 1, "BAT": 3, "AR": 1, "BOWL": 3}
XS_ROLE_MAX = {"WK": 2, "BAT": 5, "AR": 4, "BOWL": 5}
XS_TEAM_SIZE = 11
XS_MAX_CREDITS = 100.0
XS_MAX_PER_TEAM = 7


def xs_team_violations(players: Sequence[XSOptPlayer],
                       captain_id: Optional[str] = None,
                       vc_id: Optional[str] = None) -> List[str]:
    """Return human-readable rule violations (empty = valid Dream11 team)."""
    ps = list(players)
    errs: List[str] = []
    if len(ps) != XS_TEAM_SIZE:
        errs.append(f"team has {len(ps)} players, needs {XS_TEAM_SIZE}")
    credits = sum(p.credits for p in ps)
    if credits > XS_MAX_CREDITS + 1e-6:
        errs.append(f"credits {credits:.1f} exceed {XS_MAX_CREDITS}")
    roles = {}
    for p in ps:
        roles[p.role] = roles.get(p.role, 0) + 1
    for r in XS_ROLES:
        if not XS_ROLE_MIN[r] <= roles.get(r, 0) <= XS_ROLE_MAX[r]:
            errs.append(f"{r} count {roles.get(r, 0)} outside {XS_ROLE_MIN[r]}-{XS_ROLE_MAX[r]}")
    teams = {}
    for p in ps:
        teams[p.team] = teams.get(p.team, 0) + 1
    if teams and max(teams.values()) > XS_MAX_PER_TEAM:
        errs.append(f"more than {XS_MAX_PER_TEAM} players from one team")
    if len(teams) < 2 and ps:
        errs.append("both teams must be represented")
    if captain_id is not None and vc_id is not None and captain_id == vc_id:
        errs.append("captain and vice-captain must differ")
    ids = {p.player_id for p in ps}
    if captain_id is not None and captain_id not in ids:
        errs.append("captain not in team")
    if vc_id is not None and vc_id not in ids:
        errs.append("vice-captain not in team")
    return errs


# =========================================================================
# XIthSense ILP Optimizer (adapted from optimizer/lp_optimizer.py)
# =========================================================================

@dataclass
class XSSolveResult:
    players: List[XSOptPlayer]
    captain: XSOptPlayer
    vice_captain: XSOptPlayer
    solver: str
    solve_time_ms: int


def _xs_lp_solve(players: Sequence[XSOptPlayer], previous: Sequence[Set[str]],
                 max_overlap: int, min_differentials: int,
                 role_max: Dict[str, int], credit_cap: float = XS_MAX_CREDITS) -> Optional[Tuple[List[int], int, int]]:
    """PuLP ILP solver (XIthSense primary solver)."""
    try:
        import pulp  # type: ignore
    except ImportError:
        return None
    n = len(players)
    prob = pulp.LpProblem("DISHA_XS_Team", pulp.LpMaximize)
    x = [pulp.LpVariable(f"x_{i}", cat="Binary") for i in range(n)]
    c = [pulp.LpVariable(f"c_{i}", cat="Binary") for i in range(n)]
    v = [pulp.LpVariable(f"v_{i}", cat="Binary") for i in range(n)]
    s = [p.score for p in players]

    prob += pulp.lpSum(s[i] * x[i] + s[i] * c[i] + 0.5 * s[i] * v[i] for i in range(n))
    prob += pulp.lpSum(x) == XS_TEAM_SIZE
    prob += pulp.lpSum(players[i].credits * x[i] for i in range(n)) <= credit_cap
    for role in XS_ROLES:
        idx = [i for i, p in enumerate(players) if p.role == role]
        prob += pulp.lpSum(x[i] for i in idx) >= XS_ROLE_MIN[role]
        prob += pulp.lpSum(x[i] for i in idx) <= role_max[role]
    for team in {p.team for p in players}:
        idx = [i for i, p in enumerate(players) if p.team == team]
        prob += pulp.lpSum(x[i] for i in idx) <= XS_MAX_PER_TEAM
        prob += pulp.lpSum(x[i] for i in idx) >= 1
    prob += pulp.lpSum(c) == 1
    prob += pulp.lpSum(v) == 1
    for i in range(n):
        prob += c[i] <= x[i]
        prob += v[i] <= x[i]
        prob += c[i] + v[i] <= 1
    for k, prev in enumerate(previous):
        idx = [i for i, p in enumerate(players) if p.player_id in prev]
        prob += pulp.lpSum(x[i] for i in idx) <= max_overlap, f"diversity_{k}"
    if min_differentials:
        idx = [i for i, p in enumerate(players) if p.ownership < 20]
        if len(idx) >= min_differentials:
            prob += pulp.lpSum(x[i] for i in idx) >= min_differentials

    prob.solve(pulp.PULP_CBC_CMD(msg=False, timeLimit=10))
    if pulp.LpStatus[prob.status] != "Optimal":
        return None
    sel = [i for i in range(n) if (pulp.value(x[i]) or 0) > 0.5]
    cap = next(i for i in range(n) if (pulp.value(c[i]) or 0) > 0.5)
    vc = next(i for i in range(n) if (pulp.value(v[i]) or 0) > 0.5)
    return sel, cap, vc


def _xs_valid(players: Sequence[XSOptPlayer],
              role_max: Dict[str, int]) -> bool:
    if len(players) != XS_TEAM_SIZE:
        return False
    if sum(p.credits for p in players) > XS_MAX_CREDITS + 1e-9:
        return False
    counts: Dict[str, int] = {}
    teams: Dict[str, int] = {}
    for p in players:
        counts[p.role] = counts.get(p.role, 0) + 1
        teams[p.team] = teams.get(p.team, 0) + 1
    if any(not XS_ROLE_MIN[r] <= counts.get(r, 0) <= role_max[r] for r in XS_ROLES):
        return False
    return max(teams.values()) <= XS_MAX_PER_TEAM and len(teams) >= 2


def _xs_local_search(players: Sequence[XSOptPlayer], previous: Sequence[Set[str]],
                     max_overlap: int, role_max: Dict[str, int],
                     iters: int = 4000, seed: int = 7) -> Optional[List[int]]:
    """Randomised greedy construction + swap hill-climbing (GA fallback)."""
    rng = random.Random(seed)
    n = len(players)

    def ok(sel: List[int]) -> bool:
        team = [players[i] for i in sel]
        if not _xs_valid(team, role_max):
            return False
        ids = {p.player_id for p in team}
        return all(len(ids & prev) <= max_overlap for prev in previous)

    def value(sel: List[int]) -> float:
        sc = sorted((players[i].score for i in sel), reverse=True)
        return sum(sc) + sc[0] + 0.5 * sc[1]

    best: Optional[List[int]] = None
    for attempt in range(200):
        order = sorted(range(n), key=lambda i: -(players[i].score + rng.uniform(0, 15 if attempt else 0)))
        sel: List[int] = []
        need = dict(XS_ROLE_MIN)
        for i in order:
            p = players[i]
            slots_left = XS_TEAM_SIZE - len(sel)
            mandatory = sum(max(0, need[r]) for r in XS_ROLES)
            if need[p.role] <= 0 and slots_left <= mandatory:
                continue
            cand = sel + [i]
            team = [players[j] for j in cand]
            counts = {r: sum(1 for t in team if t.role == r) for r in XS_ROLES}
            tcount: Dict[str, int] = {}
            for t in team:
                tcount[t.team] = tcount.get(t.team, 0) + 1
            if counts[p.role] > role_max[p.role] or max(tcount.values()) > XS_MAX_PER_TEAM:
                continue
            if sum(t.credits for t in team) > XS_MAX_CREDITS:
                continue
            sel = cand
            need[p.role] -= 1
            if len(sel) == XS_TEAM_SIZE:
                break
        if len(sel) == XS_TEAM_SIZE and ok(sel):
            best = sel
            break
    if best is None:
        return None
    cur, cur_v = list(best), value(best)
    for _ in range(iters):
        i_out = rng.randrange(XS_TEAM_SIZE)
        j_in = rng.randrange(n)
        if j_in in cur:
            continue
        cand = list(cur)
        cand[i_out] = j_in
        if ok(cand):
            v = value(cand)
            if v > cur_v:
                cur, cur_v = cand, v
    return cur


def xs_solve_team(players: Sequence[XSOptPlayer],
                  previous: Sequence[Set[str]] = (),
                  max_overlap: int = 9,
                  min_differentials: int = 0,
                  credit_cap: float = XS_MAX_CREDITS) -> Optional[XSSolveResult]:
    """Pick optimal XI + C/VC using XIthSense ILP + local search fallback."""
    t0 = time.perf_counter()
    for relax in (0, 1):
        role_max = {r: XS_ROLE_MAX[r] + (relax if r in ("WK", "AR") else 0) for r in XS_ROLES}
        lp = _xs_lp_solve(players, previous, max_overlap, min_differentials, role_max, credit_cap)
        if lp is not None:
            sel, cap_idx, vc_idx = lp
            team = [players[i] for i in sel]
            cap = next(p for p in team if p.player_id == players[cap_idx].player_id)
            vc = next(p for p in team if p.player_id == players[vc_idx].player_id)
            return XSSolveResult(team, cap, vc, "lp",
                                 int((time.perf_counter() - t0) * 1000))
        ls = _xs_local_search(players, previous, max_overlap, role_max)
        if ls is not None:
            team = sorted((players[i] for i in ls), key=lambda p: -p.score)
            return XSSolveResult(team, team[0], team[1], "local_search",
                                 int((time.perf_counter() - t0) * 1000))
    logger.warning("XIthSense optimizer infeasible for %d players", len(players))
    return None


# =========================================================================
# XIthSense Captain Engine (adapted from optimizer/captain_engine.py)
# =========================================================================

@dataclass
class XSCaptainPick:
    player: XSOptPlayer
    pick_type: str            # best_captain | safe_captain | risk_captain
    score: float
    reasoning: str


def xs_captain_score(p: XSOptPlayer, mode: str) -> float:
    """XIthSense captain scoring."""
    if mode == "safe":
        return p.predicted_fp * 0.7 + p.ceiling * 0.15 + p.floor * 0.15
    if mode == "grand_league":
        return p.predicted_fp * 0.45 + p.ceiling * 0.55 + xs_differential_bonus(p.ownership) * 0.5 - p.ownership * 0.12
    if mode == "aggressive":
        return p.predicted_fp * 0.35 + p.ceiling * 0.65
    return p.predicted_fp * 0.65 + p.ceiling * 0.35


def xs_recommend_captains(xi: Sequence[XSOptPlayer], mode: str,
                          rotation: int = 0) -> List[XSCaptainPick]:
    """Recommend best/safe/risk captains from the XI."""
    eligible = [p for p in xi if p.confidence >= 20] or list(xi)
    ranked = sorted(eligible, key=lambda p: -xs_captain_score(p, mode))
    best = ranked[rotation % min(3, len(ranked))]
    safe_pool = [p for p in eligible if p.player_id != best.player_id]
    safe = max(safe_pool, key=lambda p: p.floor * 0.6 + p.predicted_fp * 0.4)
    used = {best.player_id, safe.player_id}
    risk_pool = [p for p in eligible
                 if p.player_id not in used and p.ownership < 15 and p.confidence < best.confidence]
    if not risk_pool:
        risk_pool = sorted((p for p in eligible if p.player_id not in used),
                           key=lambda p: p.ownership)[:3]
    risk = max(risk_pool, key=lambda p: p.ceiling) if risk_pool else None

    def reason(p: XSOptPlayer, kind: str) -> str:
        if kind == "best_captain":
            return f"Highest ceiling-weighted score — projects {p.predicted_fp:.0f} pts with {p.ceiling:.0f} ceiling"
        if kind == "safe_captain":
            return f"Most reliable floor ({p.floor:.0f} pts) with {p.confidence}% confidence"
        return f"~{p.ownership:.0f}% ownership with {p.ceiling:.0f} ceiling — leverage pick"

    picks = [
        XSCaptainPick(best, "best_captain", xs_captain_score(best, mode), reason(best, "best_captain")),
        XSCaptainPick(safe, "safe_captain", xs_captain_score(safe, mode), reason(safe, "safe_captain")),
    ]
    if risk:
        picks.append(XSCaptainPick(risk, "risk_captain", xs_captain_score(risk, mode), reason(risk, "risk_captain")))
    return picks


# =========================================================================
# XIthSense Fantasy Points Calculator (adapted from ingestion/fantasy_points.py)
# =========================================================================

XS_BATTING_POINTS = {
    "run": 1, "boundary_bonus": 1, "six_bonus": 2,
    "half_century_bonus": 8, "century_bonus": 16, "duck_penalty": -2,
}
XS_BOWLING_POINTS = {
    "wicket": 25, "lbw_bowled_bonus": 8,
    "four_wicket_bonus": 8, "five_wicket_bonus": 16, "maiden": 4,
}
XS_FIELDING_POINTS = {
    "catch": 8, "stumping": 12, "run_out_direct": 12, "run_out_indirect": 6,
}
XS_DUCK_ROLES = {"BAT", "WK", "AR"}
XS_NON_BOWLER_DISMISSALS = {
    "run out", "retired hurt", "retired out", "retired not out",
    "obstructing the field", "timed out", "handled the ball",
}


def xs_compute_batting_fp(runs: int, balls: int, fours: int, sixes: int,
                          is_dismissed: bool, match_type: str = "T20",
                          role: Optional[str] = None) -> float:
    fp = (runs * XS_BATTING_POINTS["run"]
          + fours * XS_BATTING_POINTS["boundary_bonus"]
          + sixes * XS_BATTING_POINTS["six_bonus"])
    if runs >= 100:
        fp += XS_BATTING_POINTS["century_bonus"]
    elif runs >= 50:
        fp += XS_BATTING_POINTS["half_century_bonus"]
    if is_dismissed and runs == 0 and (role is None or role in XS_DUCK_ROLES):
        fp += XS_BATTING_POINTS["duck_penalty"]
    return round(float(fp), 2)


def xs_compute_bowling_fp(wickets: int, runs_conceded: int, overs: float,
                          maidens: int, match_type: str = "T20",
                          lbw_bowled: int = 0) -> float:
    fp = wickets * XS_BOWLING_POINTS["wicket"] + lbw_bowled * XS_BOWLING_POINTS["lbw_bowled_bonus"]
    if wickets >= 5:
        fp += XS_BOWLING_POINTS["five_wicket_bonus"]
    elif wickets >= 4:
        fp += XS_BOWLING_POINTS["four_wicket_bonus"]
    fp += maidens * XS_BOWLING_POINTS["maiden"]
    return round(float(fp), 2)


def xs_compute_fielding_fp(catches: int, stumpings: int,
                           run_outs_direct: int, run_outs_indirect: int) -> float:
    fp = (catches * XS_FIELDING_POINTS["catch"]
          + stumpings * XS_FIELDING_POINTS["stumping"]
          + run_outs_direct * XS_FIELDING_POINTS["run_out_direct"]
          + run_outs_indirect * XS_FIELDING_POINTS["run_out_indirect"])
    return round(float(fp), 2)


def xs_compute_total_fp(runs: int = 0, balls: int = 0, fours: int = 0, sixes: int = 0,
                        is_dismissed: bool = False, wickets: int = 0,
                        runs_conceded: int = 0, overs: float = 0.0,
                        maidens: int = 0, lbw_bowled: int = 0,
                        catches: int = 0, stumpings: int = 0,
                        run_outs_direct: int = 0, run_outs_indirect: int = 0,
                        match_type: str = "T20",
                        role: Optional[str] = None) -> float:
    bat = xs_compute_batting_fp(runs, balls, fours, sixes, is_dismissed, match_type, role)
    bowl = xs_compute_bowling_fp(wickets, runs_conceded, overs, maidens, match_type, lbw_bowled)
    field = xs_compute_fielding_fp(catches, stumpings, run_outs_direct, run_outs_indirect)
    return round(bat + bowl + field, 2)


# =========================================================================
# XIthSense Ensemble Ensemble Adapter (adapted from backend/services/engine.py)
# =========================================================================

@dataclass
class XSPlayerScore:
    """XIthSense-style player score with ensemble breakdown."""
    player_id: str
    full_name: str
    role: str
    team: str
    credits: float
    predicted_fp: float
    fp_ceiling: float
    fp_floor: float
    confidence: int
    ownership: float
    is_differential: bool
    ensemble_score: float
    ml_score: float
    rules_score: float
    form_score: float
    live_score: float
    data_provenance: dict = field(default_factory=dict)


def xs_ensemble_score(ml: float, human_rules: float, form: float, live: float,
                      weights: Optional[Dict[str, float]] = None) -> float:
    """XIthSense ensemble: ML 40% + human rules 30% + form 20% + live 10%."""
    if weights is None:
        weights = {"ml": 0.40, "human_rules": 0.30, "form": 0.20, "live": 0.10}
    total = sum(weights.values()) or 1.0
    norm_weights = {k: v / total for k, v in weights.items()}
    return (norm_weights["ml"] * ml
            + norm_weights["human_rules"] * human_rules
            + norm_weights["form"] * form
            + norm_weights["live"] * live)


def xs_minmax(values: List[float]) -> List[float]:
    """Min-max normalize to 0-100."""
    if not values:
        return []
    lo, hi = min(values), max(values)
    if hi - lo < 1e-9:
        return [50.0] * len(values)
    return [(v - lo) / (hi - lo) * 100.0 for v in values]


# =========================================================================
# S3 Warehouse persistence for XIthSense artifacts
# =========================================================================

def xs_save_matchup_intelligence(warehouse: S3CricketWarehouse,
                                 competition: str, match_id: str,
                                 intelligence: dict) -> Optional[str]:
    """Persist matchup intelligence to S3 warehouse."""
    try:
        return warehouse.put_intelligence(
            "player-battles", competition, match_id,
            "matchup_intelligence.json",
            {
                "match_id": match_id,
                "source": "xithsense_integration",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "data_provenance": unverified_provenance().model_dump(mode="json"),
                "intelligence": intelligence,
            },
        )
    except Exception as exc:
        logger.warning("S3 warehouse put failed: %s", exc)
        return None


def xs_save_gl_lineup(warehouse: S3CricketWarehouse,
                      competition: str, match_id: str,
                      lineup: dict) -> Optional[str]:
    """Persist GL lineup to S3 warehouse."""
    try:
        return warehouse.put_optimization(
            "gl", competition, match_id,
            "gl_lineup.json",
            {
                "match_id": match_id,
                "source": "xithsense_integration",
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "data_provenance": unverified_provenance().model_dump(mode="json"),
                "lineup": lineup,
            },
        )
    except Exception as exc:
        logger.warning("S3 warehouse put failed: %s", exc)
        return None


# =========================================================================
# Module-level warehouse accessor
# =========================================================================

_warehouse_instance: Optional[S3CricketWarehouse] = None
_warehouse_lock = threading.Lock()


def get_xs_warehouse() -> S3CricketWarehouse:
    global _warehouse_instance
    with _warehouse_lock:
        if _warehouse_instance is None:
            _warehouse_instance = get_s3_warehouse()
        return _warehouse_instance


__all__ = [
    "XSOptPlayer", "XSSolveResult", "XSCaptainPick", "XSPlayerScore",
    "xs_differential_bonus", "xs_score_for_mode", "xs_estimate_ownership",
    "xs_team_violations", "xs_solve_team", "xs_recommend_captains",
    "xs_captain_score", "xs_compute_total_fp", "xs_compute_batting_fp",
    "xs_compute_bowling_fp", "xs_compute_fielding_fp",
    "xs_ensemble_score", "xs_minmax",
    "xs_save_matchup_intelligence", "xs_save_gl_lineup",
    "get_xs_warehouse",
    "XS_ROLES", "XS_ROLE_MIN", "XS_ROLE_MAX", "XS_TEAM_SIZE",
    "XS_MAX_CREDITS", "XS_MAX_PER_TEAM", "XS_MODES",
]
