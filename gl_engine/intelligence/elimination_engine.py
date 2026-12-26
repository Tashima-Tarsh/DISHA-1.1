"""Elimination & Unique-Contribution Engine + 4-Stage Match GL Formula Stack.

Computes per-player Elimination/Contribution Ledger (Unique Contribution Score
for IN picks and Fade Elimination Score for OUT chalk fades), fade-to-trump
swap audits, 4-stage match-specific scoring (Opportunity, Ceiling, Bust, GLS),
and a constrained greedy GL XI + C/VC selector.

Parameters (alpha, beta, gamma, kappa) are uncalibrated research hypotheses
until tuned on historical out-of-sample matches.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple


@dataclass(frozen=True)
class GLAsset:
    pid: str
    name: str
    team: str               # "A" or "B"
    role: str               # "WK", "BAT", "AR", "BOWL"
    credits: float
    own: float              # 0..1
    c_own: float            # 0..1
    vc_own: float           # 0..1
    proj_mean: float
    proj_p90: float
    bust_prob: float        # 0..1
    boom_prob: float        # 0..1
    has_volume: bool        # True if top-6 bat or 3+ overs

    @property
    def m_bar(self) -> float:
        flex = max(0.0, self.own - self.c_own - self.vc_own)
        return flex * 1.0 + self.vc_own * 1.5 + self.c_own * 2.0


@dataclass
class SwapAudit:
    fade_id: str
    fade_own: float
    trump_id: str
    trump_own: float
    eliminated_field_share: float   # Approx % knocked out if fade busts
    net_elimination_edge: float     # Positive => mathematically sound GL swap


@dataclass(frozen=True)
class MatchPlayerInput:
    pid: str
    name: str
    team: str               # "A" or "B"
    role: str               # "WK", "BAT", "AR", "BOWL"
    credits: float
    sel_pct: float          # 0..100
    c_pct: float            # 0..100
    vc_pct: float           # 0..100
    bat_order: int          # 1..11
    exp_balls: float
    exp_overs: float        # 0..4
    pp_overs: float
    death_overs: float
    base_mean: float
    tail_std: float
    venue_mult: float       # ~0.80..1.25
    phase_mult: float       # ~0.80..1.25
    matchup_mult: float     # ~0.80..1.25
    bust_prob: float        # 0..1
    script_fit: float       # -0.5..+0.5


def opportunity_index(p: MatchPlayerInput) -> float:
    slot_w = {1: 1.25, 2: 1.22, 3: 1.15, 4: 1.05, 5: 0.95, 6: 0.85}.get(p.bat_order, 0.40)
    bat_opp = (p.exp_balls / 25.0) * slot_w
    bowl_opp = p.exp_overs * (1.0 + 0.35 * (p.pp_overs / 2.0) + 0.50 * (p.death_overs / 2.0))
    return bat_opp + bowl_opp


def field_multiplier(p: MatchPlayerInput) -> float:
    s = p.sel_pct / 100.0
    c = p.c_pct / 100.0
    vc = p.vc_pct / 100.0
    flex = max(0.0, s - c - vc)
    return flex * 1.0 + vc * 1.5 + c * 2.0


def score_match_players(
    players: List[MatchPlayerInput],
    alpha: float = 0.55,
    beta: float = 0.60,
    gamma: float = 0.35,
    kappa: float = 1.25,
) -> Tuple[List[Dict[str, float | str]], List[Dict[str, float | str]]]:
    """4-stage match-specific GL scoring (Opportunity -> Ceiling -> Bust -> GLS/FGS)."""
    picks, fades = [], []
    for p in players:
        opp = opportunity_index(p)
        gate = 1.0 if opp >= 1.15 else 0.35
        ceiling = (
            p.base_mean * p.venue_mult * p.phase_mult * p.matchup_mult
            + kappa * p.tail_std
        )
        s = p.sel_pct / 100.0
        rarity = (1.0 - min(max(s, 0.0), 0.98)) ** alpha
        script_adj = max(0.2, 1.0 + beta * p.script_fit)
        gls = (ceiling * gate / (max(p.credits, 1.0) ** gamma)) * rarity * script_adj

        m_bar = field_multiplier(p)
        fgs = m_bar * p.bust_prob * max(0.0, 1.0 - p.script_fit)

        c_lev = (2.0 - m_bar) * ceiling * gate
        vc_lev = (1.5 - m_bar) * ceiling * gate

        picks.append({
            "pid": p.pid, "name": p.name, "sel_pct": p.sel_pct,
            "opp": round(opp, 2), "ceiling": round(ceiling, 1),
            "gls": round(gls, 2), "c_lev": round(c_lev, 1), "vc_lev": round(vc_lev, 1),
        })
        fades.append({
            "pid": p.pid, "name": p.name, "sel_pct": p.sel_pct,
            "m_bar": round(m_bar, 2), "bust_prob": p.bust_prob, "fgs": round(fgs, 2),
        })

    picks.sort(key=lambda r: r["gls"], reverse=True)
    fades.sort(key=lambda r: r["fgs"], reverse=True)
    return picks, fades


def compute_elimination_ledger(
    assets: List[GLAsset],
    selected_ids: set[str],
    cap_id: str,
    vc_id: str,
    alpha: float = 0.6,
) -> List[Dict[str, float | str | bool]]:
    """Per-player audit showing IN Unique Contribution Score and OUT Fade Elimination Score."""
    ledger: List[Dict[str, float | str | bool]] = []
    for a in assets:
        if a.pid in selected_ids:
            mult = 2.0 if a.pid == cap_id else (1.5 if a.pid == vc_id else 1.0)
            lev_gap = mult - a.m_bar
            rarity = (1.0 - min(max(a.own, 0.0), 1.0)) ** alpha
            ucs = lev_gap * a.proj_p90 * rarity
            ledger.append({
                "pid": a.pid,
                "name": a.name,
                "status": f"IN ({mult:.1f}x)",
                "own_pct": round(a.own * 100, 1),
                "field_eliminated_if_boom_pct": round((1.0 - a.own) * 100, 1),
                "score": round(ucs, 2),
                "volume_ok": a.has_volume,
            })
        else:
            fes = a.m_bar * a.bust_prob * (1.0 + a.own)
            ledger.append({
                "pid": a.pid,
                "name": a.name,
                "status": "FADED (OUT)",
                "own_pct": round(a.own * 100, 1),
                "field_eliminated_if_boom_pct": 0.0,
                "score": round(fes, 2),
                "volume_ok": a.has_volume,
            })
    return ledger


def evaluate_fade_to_trump_swap(fade: GLAsset, trump: GLAsset) -> SwapAudit:
    """Test whether dropping high-owned chalk for a low-owned trump yields positive GL edge."""
    elim_share = fade.own * fade.bust_prob
    hit_edge = (fade.own * fade.bust_prob * fade.proj_mean) + (
        (1.0 - trump.own) * trump.boom_prob * trump.proj_p90
    )
    boom_penalty = (2.0 - fade.m_bar) * (1.0 - fade.bust_prob) * fade.proj_p90 * 0.65
    return SwapAudit(
        fade_id=fade.pid,
        fade_own=fade.own,
        trump_id=trump.pid,
        trump_own=trump.own,
        eliminated_field_share=round(elim_share * 100, 2),
        net_elimination_edge=round(hit_edge - boom_penalty, 2),
    )


def select_elimination_gl_xi(
    assets: List[GLAsset],
    budget: float = 100.0,
    min_trumps: int = 2,
    max_trumps: int = 3,
    trump_cap: float = 0.28,
) -> Tuple[List[GLAsset], GLAsset, GLAsset]:
    """Greedy constrained selector maximizing Unique Contribution + Fade Elimination."""
    if len(assets) < 11:
        raise ValueError("At least 11 GLAssets required")
    role_bounds = {"WK": (1, 4), "BAT": (3, 6), "AR": (1, 4), "BOWL": (3, 6)}
    scored = []
    for a in assets:
        vol_bonus = 1.15 if a.has_volume else 0.35
        rarity = (1.0 - min(max(a.own, 0.0), 1.0)) ** 0.55
        contrib = (a.boom_prob * a.proj_p90 * rarity + a.bust_prob * a.own * 35.0) * vol_bonus
        scored.append((contrib, a))
    scored.sort(key=lambda x: x[0], reverse=True)

    chosen: List[GLAsset] = []
    role_cnt = {r: 0 for r in role_bounds}
    team_cnt = {"A": 0, "B": 0}
    trump_cnt = 0
    spent = 0.0

    for role, (lo, _) in role_bounds.items():
        cands = [a for _, a in scored if a.role == role and a not in chosen]
        for a in cands:
            if role_cnt[role] >= lo:
                break
            if spent + a.credits <= budget and team_cnt[a.team] < 7:
                is_t = a.own <= trump_cap and a.has_volume
                if is_t and trump_cnt >= max_trumps:
                    continue
                chosen.append(a)
                role_cnt[role] += 1
                team_cnt[a.team] += 1
                trump_cnt += int(is_t)
                spent += a.credits

    for _, a in scored:
        if len(chosen) == 11:
            break
        if a in chosen:
            continue
        _, hi = role_bounds[a.role]
        if role_cnt[a.role] >= hi or team_cnt[a.team] >= 7 or spent + a.credits > budget:
            continue
        is_t = a.own <= trump_cap and a.has_volume
        remaining_slots = 11 - len(chosen)
        if is_t and trump_cnt >= max_trumps:
            continue
        if not is_t and trump_cnt < min_trumps and remaining_slots <= (min_trumps - trump_cnt):
            continue
        chosen.append(a)
        role_cnt[a.role] += 1
        team_cnt[a.team] += 1
        trump_cnt += int(is_t)
        spent += a.credits

    if len(chosen) < 2:
        raise ValueError("Unable to select at least 2 players for C/VC")

    ranked_armband = sorted(
        chosen,
        key=lambda p: ((2.0 - p.m_bar) if p.own <= 0.35 else (1.4 - p.m_bar)) * p.proj_p90 * (1.0 if p.has_volume else 0.4),
        reverse=True,
    )
    cap = ranked_armband[0]
    vc = next(p for p in ranked_armband[1:] if p.pid != cap.pid)
    return chosen, cap, vc


def build_assets_from_analysis(
    rows: List[Dict[str, Any]],
    hidden_gems_report: Dict[str, Any],
) -> List[GLAsset]:
    """Convert DISHA pool rows + hidden_gems scenario stats into GLAssets (only when ownership exists)."""
    by_id: Dict[str, Dict[str, Any]] = {}
    for key in ("player_metrics", "top_hidden_gems", "top_differential_players", "top_overselected_traps"):
        for item in hidden_gems_report.get(key, []) or []:
            by_id[str(item["id"])] = item

    assets: List[GLAsset] = []
    for row in rows:
        own_val = row.get("ownership")
        if own_val is None:
            continue
        pid = str(row["id"])
        stat = by_id.get(pid, {})
        own = float(own_val) / 100.0
        c_own = float(row.get("captain_ownership") or 0.0) / 100.0
        vc_own = float(row.get("vice_ownership") or 0.0) / 100.0
        p50 = float(stat.get("p50", row.get("proj_mean", 35.0)))
        p90 = float(stat.get("p90", max(p50 * 1.8, 70.0)))
        bust_prob = float(stat.get("nonpositive_score_share", 0.25))
        boom_prob = float(stat.get("top_eleven_score_share_including_ties", 0.45))
        assets.append(GLAsset(
            pid=pid,
            name=str(row["name"]),
            team=str(row["side"]),
            role=str(row["role"]),
            credits=float(row.get("credits", 8.5)),
            own=own,
            c_own=c_own,
            vc_own=vc_own,
            proj_mean=p50,
            proj_p90=p90,
            bust_prob=bust_prob,
            boom_prob=boom_prob,
            has_volume=bool(row.get("has_volume", True)),
        ))
    return assets


def run_elimination_audit_for_lineup(
    rows: List[Dict[str, Any]],
    hidden_gems_report: Dict[str, Any],
    selected_ids: set[str],
    cap_id: str,
    vc_id: str,
) -> Optional[Dict[str, Any]]:
    """Compute elimination ledger and top fade-to-trump swap audits for a selected XI."""
    assets = build_assets_from_analysis(rows, hidden_gems_report)
    if len(assets) < 2:
        return None
    ledger = compute_elimination_ledger(assets, selected_ids, cap_id, vc_id)
    fades = sorted((a for a in assets if a.pid not in selected_ids and a.own >= 0.50), key=lambda a: a.own, reverse=True)
    trumps = sorted((a for a in assets if a.pid in selected_ids and a.own <= 0.30 and a.has_volume), key=lambda a: a.proj_p90, reverse=True)
    swaps = [
        evaluate_fade_to_trump_swap(f, t).__dict__
        for f in fades[:2]
        for t in trumps[:2]
    ]
    return {
        "status": "ELIMINATION_LEDGER_RESEARCH_NOT_CALIBRATED",
        "validated": False,
        "ledger": ledger,
        "swap_audits": swaps,
    }
