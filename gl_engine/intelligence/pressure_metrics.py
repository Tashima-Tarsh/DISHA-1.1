"""Dot-ball pressure streaks, boundary-onset, and 1-based phase split metrics.

Clean-room pure-Python mathematical implementation. Design concepts informed by
`nsaranga/cricketstats` (GPL-3.0, zero code copied) and the 1-based phase-bound
off-by-one lesson documented in `asaraog/mcp-cricket` (BSD-3-Clause).
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Iterable, Sequence


def safe_ratio(numerator: float, denominator: float, *, multiplier: float = 1.0, digits: int = 2) -> float | None:
    """Return rounded numerator/denominator * multiplier, or None if denominator is zero."""
    if not denominator:
        return None
    return round((numerator / denominator) * multiplier, digits)


def first_boundary_ball(runs_per_ball: Sequence[int]) -> int | None:
    """Return 1-based index of the earliest 4 or 6 faced, or None if no boundary occurred."""
    for idx, runs in enumerate(runs_per_ball, start=1):
        if runs in (4, 6):
            return idx
    return None


def dot_ball_streaks(runs_per_ball: Sequence[int]) -> list[int]:
    """Return lengths of consecutive zero-run deliveries in sequence."""
    streaks: list[int] = []
    cur = 0
    for runs in runs_per_ball:
        if runs == 0:
            cur += 1
        elif cur > 0:
            streaks.append(cur)
            cur = 0
    if cur > 0:
        streaks.append(cur)
    return streaks


def pressure_metrics_for_sequence(runs_per_ball: Sequence[int]) -> dict[str, Any]:
    """Compute boundary-onset, dot-streak pressure, and recovery metrics for one ball sequence."""
    n = len(runs_per_ball)
    dots = sum(1 for r in runs_per_ball if r == 0)
    streaks = dot_ball_streaks(runs_per_ball)
    pressure_streaks_3plus = sum(1 for s in streaks if s >= 3)
    return {
        "balls": n,
        "runs": sum(runs_per_ball),
        "strike_rate": safe_ratio(sum(runs_per_ball), n, multiplier=100.0),
        "dot_pct": safe_ratio(dots, n, multiplier=100.0),
        "first_boundary_ball": first_boundary_ball(runs_per_ball),
        "dot_streaks": streaks,
        "max_dot_streak": max(streaks) if streaks else 0,
        "pressure_streaks_3plus": pressure_streaks_3plus,
    }


def phase_name_1based(over_num_1based: int, total_overs: int = 20) -> str:
    """1-based phase names avoiding the classic 0-based over-20 omission bug."""
    if total_overs >= 50:
        if over_num_1based <= 10:
            return "powerplay (1-10)"
        if over_num_1based <= 40:
            return "middle (11-40)"
        return "death (41-50)"
    if over_num_1based <= 6:
        return "powerplay (1-6)"
    if over_num_1based <= 15:
        return "middle (7-15)"
    return "death (16-20)"


def aggregate_player_pressure(
    matches: Iterable[dict[str, Any]],
    *,
    before: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Aggregate batting pressure resistance and bowling dot-streak creation strictly before `before`."""
    bat_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "innings": 0, "balls": 0, "runs": 0, "dots": 0, "boundaries": 0,
        "first_boundary_balls": [], "pressure_3plus": 0, "max_dot_streak": 0,
    })
    bowl_stats: dict[str, dict[str, Any]] = defaultdict(lambda: {
        "spells": 0, "legal_balls": 0, "runs_conceded": 0, "dots": 0,
        "wickets": 0, "pressure_3plus": 0, "max_dot_streak": 0,
    })

    for m in matches:
        info = m.get("info") or {}
        dt = max(str(d) for d in (info.get("dates") or [""]))
        if before is not None and dt >= before:
            continue
        reg = (info.get("registry") or {}).get("people") or {}
        for inn in (m.get("innings") or [])[:2]:
            if inn.get("super_over"):
                continue
            bat_seqs: dict[str, list[int]] = defaultdict(list)
            bowl_seqs: dict[str, list[int]] = defaultdict(list)
            bowl_w: dict[str, int] = defaultdict(int)
            bowl_r: dict[str, int] = defaultdict(int)
            for over in inn.get("overs") or []:
                for d in over.get("deliveries") or []:
                    ex = d.get("extras") or {}
                    bt = reg.get(d.get("batter", ""), d.get("batter", ""))
                    bw = reg.get(d.get("bowler", ""), d.get("bowler", ""))
                    rb = int((d.get("runs") or {}).get("batter", 0))
                    rt = int((d.get("runs") or {}).get("total", 0))
                    if bt and "wides" not in ex:
                        bat_seqs[bt].append(rb)
                    if bw:
                        rc = rb + int(ex.get("wides", 0)) + int(ex.get("noballs", 0))
                        bowl_r[bw] += rc
                        if "wides" not in ex and "noballs" not in ex:
                            bowl_seqs[bw].append(0 if rt == 0 else rc)
                        for w in d.get("wickets") or []:
                            if w.get("kind") not in ("run out", "retired hurt", "retired out", "obstructing the field"):
                                bowl_w[bw] += 1
            for cid, seq in bat_seqs.items():
                pm = pressure_metrics_for_sequence(seq)
                st = bat_stats[cid]
                st["innings"] += 1
                st["balls"] += pm["balls"]
                st["runs"] += pm["runs"]
                st["dots"] += sum(1 for r in seq if r == 0)
                st["boundaries"] += sum(1 for r in seq if r in (4, 6))
                if pm["first_boundary_ball"] is not None:
                    st["first_boundary_balls"].append(pm["first_boundary_ball"])
                st["pressure_3plus"] += pm["pressure_streaks_3plus"]
                st["max_dot_streak"] = max(st["max_dot_streak"], pm["max_dot_streak"])
            for cid, seq in bowl_seqs.items():
                pm = pressure_metrics_for_sequence(seq)
                st = bowl_stats[cid]
                st["spells"] += 1
                st["legal_balls"] += pm["balls"]
                st["runs_conceded"] += bowl_r[cid]
                st["dots"] += sum(1 for r in seq if r == 0)
                st["wickets"] += bowl_w[cid]
                st["pressure_3plus"] += pm["pressure_streaks_3plus"]
                st["max_dot_streak"] = max(st["max_dot_streak"], pm["max_dot_streak"])

    out: dict[str, dict[str, Any]] = {}
    for cid in set(bat_stats) | set(bowl_stats):
        b = bat_stats.get(cid)
        w = bowl_stats.get(cid)
        entry: dict[str, Any] = {}
        if b and b["balls"] > 0:
            fb = sorted(b["first_boundary_balls"])
            entry["batting"] = {
                "innings": b["innings"],
                "balls": b["balls"],
                "strike_rate": safe_ratio(b["runs"], b["balls"], multiplier=100.0),
                "dot_pct": safe_ratio(b["dots"], b["balls"], multiplier=100.0),
                "boundary_pct": safe_ratio(b["boundaries"], b["balls"], multiplier=100.0),
                "median_first_boundary_ball": fb[len(fb) // 2] if fb else None,
                "pressure_3plus_per_innings": safe_ratio(b["pressure_3plus"], b["innings"]),
                "max_dot_streak": b["max_dot_streak"],
            }
        if w and w["legal_balls"] > 0:
            entry["bowling"] = {
                "spells": w["spells"],
                "legal_balls": w["legal_balls"],
                "economy": safe_ratio(w["runs_conceded"] * 6.0, w["legal_balls"]),
                "dot_pct": safe_ratio(w["dots"], w["legal_balls"], multiplier=100.0),
                "wickets": w["wickets"],
                "pressure_3plus_per_spell": safe_ratio(w["pressure_3plus"], w["spells"]),
                "max_dot_streak": w["max_dot_streak"],
            }
        out[cid] = entry
    return out
