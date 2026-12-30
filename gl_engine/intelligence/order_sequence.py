"""Deterministic batting-order and bowling-order sequence extraction.

Pure-Python implementation of the window-function semantics from MIT-licensed
`shsiddhant/cricket-warehouse` (`fct_batting_order.sql`, `fct_bowling_order.sql`,
pinned revision `2f18be9052f1`). Zero dbt/SQL runtime dependency.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from typing import Any, Iterable


def _match_date(match: dict[str, Any]) -> str:
    return max(str(d) for d in ((match.get("info") or {}).get("dates") or [""]))


def extract_batting_order(innings: dict[str, Any]) -> dict[str, int]:
    """Return {player_name: 1-based batting position} using MIN(ball_in_innings)
    with striker priority=1 over non_striker priority=2."""
    first_seen: dict[str, tuple[int, int]] = {}
    ball_idx = 0
    for over in innings.get("overs") or []:
        for delivery in over.get("deliveries") or []:
            ball_idx += 1
            for role_key, priority in (("batter", 1), ("non_striker", 2)):
                player = delivery.get(role_key)
                if not player:
                    continue
                cand = (ball_idx, priority)
                if player not in first_seen or cand < first_seen[player]:
                    first_seen[player] = cand
    ordered = sorted(first_seen.items(), key=lambda kv: (kv[1][0], kv[1][1], kv[0]))
    return {player: pos for pos, (player, _) in enumerate(ordered, start=1)}


def extract_bowling_order(innings: dict[str, Any]) -> dict[str, int]:
    """Return {bowler_name: 1-based bowling entry position} using MIN(ball_in_innings)."""
    first_seen: dict[str, int] = {}
    ball_idx = 0
    for over in innings.get("overs") or []:
        for delivery in over.get("deliveries") or []:
            ball_idx += 1
            bowler = delivery.get("bowler")
            if bowler and bowler not in first_seen:
                first_seen[bowler] = ball_idx
    ordered = sorted(first_seen.items(), key=lambda kv: (kv[1], kv[0]))
    return {bowler: pos for pos, (bowler, _) in enumerate(ordered, start=1)}


def player_order_profiles(
    matches: Iterable[dict[str, Any]],
    *,
    before: str | None = None,
) -> dict[str, dict[str, Any]]:
    """Aggregate empirical batting-slot and bowling-phase deployment strictly before `before`."""
    bat_slots: dict[str, list[int]] = defaultdict(list)
    bowl_slots: dict[str, list[int]] = defaultdict(list)
    phase_balls: dict[str, Counter[str]] = defaultdict(Counter)
    innings_played: Counter[str] = Counter()

    for m in matches:
        if before is not None and _match_date(m) >= before:
            continue
        info = m.get("info") or {}
        registry = (info.get("registry") or {}).get("people") or {}
        for inn in (m.get("innings") or [])[:2]:
            if inn.get("super_over"):
                continue
            bat_ord = extract_batting_order(inn)
            bowl_ord = extract_bowling_order(inn)
            for name, pos in bat_ord.items():
                cid = registry.get(name, name)
                bat_slots[cid].append(pos)
                innings_played[cid] += 1
            for name, pos in bowl_ord.items():
                cid = registry.get(name, name)
                bowl_slots[cid].append(pos)
            for over in inn.get("overs") or []:
                over_num_1 = int(over.get("over", 0)) + 1
                phase = "pp" if over_num_1 <= 6 else ("mid" if over_num_1 <= 15 else "death")
                for d in over.get("deliveries") or []:
                    ex = d.get("extras") or {}
                    if "wides" not in ex and "noballs" not in ex:
                        bw = d.get("bowler")
                        if bw:
                            phase_balls[registry.get(bw, bw)][phase] += 1

    profiles: dict[str, dict[str, Any]] = {}
    all_ids = set(bat_slots) | set(bowl_slots)
    for cid in all_ids:
        bs = sorted(bat_slots.get(cid, []))
        ws = sorted(bowl_slots.get(cid, []))
        pb = phase_balls.get(cid, Counter())
        total_b = sum(pb.values())
        profiles[cid] = {
            "bat_innings": len(bs),
            "median_bat_slot": bs[len(bs) // 2] if bs else None,
            "top3_rate": round(sum(1 for x in bs if x <= 3) / len(bs), 3) if bs else 0.0,
            "middle4_6_rate": round(sum(1 for x in bs if 4 <= x <= 6) / len(bs), 3) if bs else 0.0,
            "bowl_innings": len(ws),
            "median_bowl_slot": ws[len(ws) // 2] if ws else None,
            "pp_ball_share": round(pb["pp"] / total_b, 3) if total_b else 0.0,
            "mid_ball_share": round(pb["mid"] / total_b, 3) if total_b else 0.0,
            "death_ball_share": round(pb["death"] / total_b, 3) if total_b else 0.0,
            "total_legal_balls_bowled": total_b,
        }
    return profiles
