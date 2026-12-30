"""Chronological team Elo ratings and empirical-Bayes venue/league par scores.

Adapted from design patterns in BSD-3-Clause licensed `asaraog/mcp-cricket`
(`internal/explainer/elo.go`, `internal/explainer/par.go`, pinned revision
`fce7f7ff7da8`). Zero external dependencies; strictly chronological cutoffs so
no future match outcome leaks into an earlier prediction.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict
from typing import Any, Iterable

_PUNCT_RE = re.compile(r"[^a-z0-9 ]")


def ground_key(venue: str | None) -> str:
    """Normalize noisy venue strings using the ground name before the first comma."""
    if not venue:
        return ""
    head = venue.split(",", 1)[0].lower()
    return " ".join(_PUNCT_RE.sub("", head).split())


def elo_pool_for(match: dict[str, Any]) -> str:
    """Separate pools by format/gender/balls-per-over to prevent cross-pool contamination."""
    info = match.get("info", {})
    bpo = info.get("balls_per_over", 6)
    overs = info.get("overs", 20)
    gender = str(info.get("gender", "male")).lower()
    event_name = str((info.get("event") or {}).get("name", "")).lower()
    if bpo == 5 or "hundred" in event_name:
        return "hnd-w" if gender == "female" else "hnd"
    if overs and overs >= 50:
        return "50-w" if gender == "female" else "50"
    return "20-w" if gender == "female" else "20"


def league_key_for(match: dict[str, Any]) -> str:
    """Normalize competition/event name into a canonical league bucket."""
    info = match.get("info", {})
    raw = str((info.get("event") or {}).get("name", "") or info.get("match_type", "")).lower()
    if "big bash" in raw:
        return "wbbl" if str(info.get("gender", "")).lower() == "female" else "bbl"
    if "indian premier" in raw:
        return "ipl"
    if "caribbean premier" in raw:
        return "cpl"
    if "pakistan super" in raw:
        return "psl"
    if "major league" in raw:
        return "mlc"
    if "sa20" in raw:
        return "sa20"
    if "ilt20" in raw or "international league t20" in raw:
        return "ilt20"
    if str(info.get("match_type", "")).lower() in ("t20", "it20"):
        return "t20s_female" if str(info.get("gender", "")).lower() == "female" else "t20s_male"
    if str(info.get("match_type", "")).lower() in ("odi", "odm"):
        return "odis_female" if str(info.get("gender", "")).lower() == "female" else "odis_male"
    return "other"


def _match_date(match: dict[str, Any]) -> str:
    dates = (match.get("info") or {}).get("dates") or [""]
    return max(str(d) for d in dates)


def _first_innings_total(match: dict[str, Any]) -> int | None:
    innings = match.get("innings") or []
    if not innings:
        return None
    inn = innings[0]
    if inn.get("super_over"):
        return None
    total = 0
    balls = 0
    for over in inn.get("overs") or []:
        for d in over.get("deliveries") or []:
            total += int((d.get("runs") or {}).get("total", 0))
            ex = d.get("extras") or {}
            if "wides" not in ex and "noballs" not in ex:
                balls += 1
    if balls == 0:
        return None
    return total


def _expected_score(r_a: float, r_b: float) -> float:
    return 1.0 / (1.0 + math.pow(10.0, (r_b - r_a) / 400.0))


def elo_diff_feature(
    r_a: float, games_a: int, r_b: float, games_b: int, *, shrink_games: float = 20.0
) -> float:
    """Scaled Elo gap shrunk toward 0 for low-history teams."""
    g = min(games_a, games_b)
    conf = g / (g + shrink_games) if shrink_games > 0 else 1.0
    return ((r_a - r_b) / 400.0) * conf


def build_elo_ratings(
    matches: Iterable[dict[str, Any]],
    *,
    before: str | None = None,
    k: float = 24.0,
    base: float = 1500.0,
) -> dict[str, dict[str, tuple[float, int]]]:
    """Compute chronological separate-pool team Elo ratings strictly before `before`."""
    ordered = sorted(
        (m for m in matches if before is None or _match_date(m) < before),
        key=_match_date,
    )
    pools: dict[str, dict[str, tuple[float, int]]] = defaultdict(dict)
    for m in ordered:
        info = m.get("info") or {}
        teams = info.get("teams") or []
        if len(teams) != 2:
            continue
        outcome = info.get("outcome") or {}
        winner = outcome.get("winner")
        result = outcome.get("result")
        if winner == teams[0]:
            s_a = 1.0
        elif winner == teams[1]:
            s_a = 0.0
        elif result == "tie":
            s_a = 0.5
        else:
            continue
        pool = pools[elo_pool_for(m)]
        t_a, t_b = teams[0].strip().lower(), teams[1].strip().lower()
        r_a, g_a = pool.get(t_a, (base, 0))
        r_b, g_b = pool.get(t_b, (base, 0))
        e_a = _expected_score(r_a, r_b)
        pool[t_a] = (r_a + k * (s_a - e_a), g_a + 1)
        pool[t_b] = (r_b + k * ((1.0 - s_a) - (1.0 - e_a)), g_b + 1)
    return {p: dict(v) for p, v in pools.items()}


def build_par_table(
    matches: Iterable[dict[str, Any]],
    *,
    before: str | None = None,
    shrink_k: float = 15.0,
) -> dict[str, Any]:
    """Hierarchical ground -> league -> global empirical-Bayes first-innings par table."""
    global_sums: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0])
    league_sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    ground_sums: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    ground_league: dict[str, str] = {}
    for m in matches:
        if before is not None and _match_date(m) >= before:
            continue
        info = m.get("info") or {}
        if info.get("outcome", {}).get("result") == "no result":
            continue
        total = _first_innings_total(m)
        if total is None:
            continue
        full = 50 if (info.get("overs") or 20) > 20 else 20
        lk = f"{league_key_for(m)}|{full}"
        gk = f"{ground_key(info.get('venue'))}|{full}"
        global_sums[full][0] += total
        global_sums[full][1] += 1.0
        league_sums[lk][0] += total
        league_sums[lk][1] += 1.0
        if gk != f"|{full}":
            ground_sums[gk][0] += total
            ground_sums[gk][1] += 1.0
            ground_league[gk] = lk

    global_par = {str(k): s / n for k, (s, n) in global_sums.items() if n > 0}
    league_par = {k: s / n for k, (s, n) in league_sums.items() if n > 0}
    ground_par: dict[str, float] = {}
    ground_counts: dict[str, int] = {}
    for gk, (s, n) in ground_sums.items():
        full_str = gk.rsplit("|", 1)[1]
        prior = league_par.get(ground_league[gk], global_par.get(full_str, 165.0 if full_str == "20" else 285.0))
        ground_par[gk] = (s + shrink_k * prior) / (n + shrink_k)
        ground_counts[gk] = int(n)
    return {
        "schema": "disha.elo-par.v1",
        "before": before,
        "shrink_k": shrink_k,
        "global": global_par,
        "league": league_par,
        "ground": ground_par,
        "ground_counts": ground_counts,
        "unique_grounds": len(ground_par),
    }


def par_for(
    par_table: dict[str, Any],
    venue: str | None,
    league: str,
    *,
    total_overs: int = 20,
) -> float:
    """Lookup shrunk par with fallback chain ground -> league -> global -> default."""
    full = 50 if total_overs > 20 else 20
    gk = f"{ground_key(venue)}|{full}"
    lk = f"{league.lower().strip()}|{full}"
    base = par_table.get("ground", {}).get(gk)
    if base is None:
        base = par_table.get("league", {}).get(lk)
    if base is None:
        base = par_table.get("global", {}).get(str(full))
    if base is None:
        base = 285.0 if full == 50 else 165.0
    return float(base) * (float(total_overs) / float(full))


def benchmark_elo_par_chronological(
    matches: Iterable[dict[str, Any]],
    *,
    k: float = 24.0,
    base: float = 1500.0,
    shrink_k: float = 15.0,
    warmup_matches: int = 25,
) -> dict[str, Any]:
    """Evaluate strictly out-of-sample chronological Elo winner log-loss & par MAE."""
    ordered = sorted(matches, key=_match_date)
    pools: dict[str, dict[str, tuple[float, int]]] = defaultdict(dict)
    par_g_sum: dict[int, list[float]] = defaultdict(lambda: [0.0, 0.0])
    par_l_sum: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])
    par_v_sum: dict[str, list[float]] = defaultdict(lambda: [0.0, 0.0])

    elo_losses, coin_losses, elo_briers, coin_briers = [], [], [], []
    par_errs, const_errs = [], []
    evaluated_elo = 0
    evaluated_par = 0

    for idx, m in enumerate(ordered):
        info = m.get("info") or {}
        teams = info.get("teams") or []
        if len(teams) != 2:
            continue
        full = 50 if (info.get("overs") or 20) > 20 else 20
        lk = f"{league_key_for(m)}|{full}"
        gk = f"{ground_key(info.get('venue'))}|{full}"
        default_const = 285.0 if full == 50 else 165.0

        # Predict par BEFORE seeing match
        total = _first_innings_total(m)
        if total is not None and idx >= warmup_matches:
            g_mean = (par_g_sum[full][0] / par_g_sum[full][1]) if par_g_sum[full][1] > 0 else default_const
            l_mean = (par_l_sum[lk][0] / par_l_sum[lk][1]) if par_l_sum[lk][1] > 0 else g_mean
            vs, vn = par_v_sum[gk]
            pred_par = (vs + shrink_k * l_mean) / (vn + shrink_k)
            par_errs.append(abs(total - pred_par))
            const_errs.append(abs(total - default_const))
            evaluated_par += 1

        # Update par AFTER predicting
        if total is not None and info.get("outcome", {}).get("result") != "no result":
            par_g_sum[full][0] += total; par_g_sum[full][1] += 1.0
            par_l_sum[lk][0] += total; par_l_sum[lk][1] += 1.0
            par_v_sum[gk][0] += total; par_v_sum[gk][1] += 1.0

        outcome = info.get("outcome") or {}
        winner = outcome.get("winner")
        if winner == teams[0]:
            s_a = 1.0
        elif winner == teams[1]:
            s_a = 0.0
        else:
            continue
        pname = elo_pool_for(m)
        pool = pools[pname]
        t_a, t_b = teams[0].strip().lower(), teams[1].strip().lower()
        r_a, g_a = pool.get(t_a, (base, 0))
        r_b, g_b = pool.get(t_b, (base, 0))
        p_a = _expected_score(r_a, r_b)
        if idx >= warmup_matches:
            p_clip = min(1.0 - 1e-12, max(1e-12, p_a))
            elo_losses.append(-(s_a * math.log(p_clip) + (1.0 - s_a) * math.log(1.0 - p_clip)))
            coin_losses.append(math.log(2.0))
            elo_briers.append((p_a - s_a) ** 2)
            coin_briers.append(0.25)
            evaluated_elo += 1
        pool[t_a] = (r_a + k * (s_a - p_a), g_a + 1)
        pool[t_b] = (r_b + k * ((1.0 - s_a) - (1.0 - p_a)), g_b + 1)

    return {
        "schema": "disha.elo-par-benchmark.v1",
        "total_matches": len(ordered),
        "warmup_matches": warmup_matches,
        "evaluated_elo_matches": evaluated_elo,
        "elo_log_loss": round(sum(elo_losses) / evaluated_elo, 5) if evaluated_elo else None,
        "baseline_coin_log_loss": round(sum(coin_losses) / evaluated_elo, 5) if evaluated_elo else None,
        "elo_brier": round(sum(elo_briers) / evaluated_elo, 5) if evaluated_elo else None,
        "baseline_coin_brier": round(sum(coin_briers) / evaluated_elo, 5) if evaluated_elo else None,
        "evaluated_par_matches": evaluated_par,
        "shrunk_par_mae": round(sum(par_errs) / evaluated_par, 3) if evaluated_par else None,
        "constant_par_mae": round(sum(const_errs) / evaluated_par, 3) if evaluated_par else None,
    }
