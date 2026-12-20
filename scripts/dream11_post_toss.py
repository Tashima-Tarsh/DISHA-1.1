#!/usr/bin/env python3
"""Post-toss Dream11 intake (from contest screenshot) -> ranked Top-5 teams.

Screenshot fields per player: name, team, role, credits, selection %,
C %, VC %. Plus match header: teams, venue, toss winner/decision,
league type and spots (contest size shown on the screenshot).

Usage:
  python scripts/dream11_post_toss.py --template > intake.json
  python scripts/dream11_post_toss.py intake.json
  python scripts/dream11_post_toss.py intake.json --out out.json --md top5.md

Honesty: ranking is by OUR projected points (screenshot-derived heuristic
when no projection is supplied), NOT a calibrated Dream11 contest rank.
No Rank-1 / profit guarantee (see README non-negotiables).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

ROLE_BASE = {"WK": 3.0, "BAT": 2.0, "AR": 4.0, "BOWL": 3.0}
TEMPLATE = {
    "_how_to_fill_from_screenshot": (
        "One row per Playing-XI player (22 total). Copy exactly as shown: "
        "name under team, Cr, Sel%, C%, VC%. Role = WK/BAT/AR/BOWL tab on screenshot. "
        "projected_points is OPTIONAL - if blank/null, a transparent heuristic is used "
        "(18 + 2.6*credits + 0.10*sel% + role bonus), labelled screenshot_derived_heuristic."
    ),
    "match": {
        "match_id": "replace-me",
        "home_team": "TEAM_A",
        "away_team": "TEAM_B",
        "venue": "Stadium name",
        "toss_winner": "TEAM_A",
        "toss_decision": "bat",
        # Optional, from the Stats/Venue screenshot (e.g Dubai: Good for
        # Pacers, 1st inn avg 154, 2nd inn avg 143, avg runs 148):
        "venue_stats": {"pitch": "Good for Pacers", "avg_first_innings": 154,
                        "avg_second_innings": 143, "avg_runs": 148},
        "league_type": "grand_league",
        "spots": 700000,
        "entries": 1,
    },
    "min_credits": 0,
    "max_credits": 100,
    "preferred_captain": "",
    "preferred_vice_captain": "",
    "locked": [],
    "excluded": [],
    "players": [
        {"name": "Example Player", "team": "TEAM_A", "role": "WK", "credits": 9.0,
         "sel_pct": 85.2, "c_pct": 32.1, "vc_pct": 18.4,
         "batting_order": 1, "expected_overs": 0.0, "projected_points": None}
    ],
}


def slug(name: str, team: str, i: int) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")
    return f"{s}-{team.lower()}-{i}" if s else f"p{i}"


def parse_spots(v) -> int | None:
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return int(v)
    m = re.sub(r"[^0-9.]", "", str(v).replace(",", ""))
    return int(float(m)) if m else None


def estimate_points(p: dict) -> float:
    """Transparent screenshot heuristic. NOT a trained-model projection."""
    return round(
        18.0 + 2.6 * float(p["credits"]) + 0.10 * float(p.get("sel_pct") or 0.0)
        + ROLE_BASE.get(str(p["role"]).upper(), 2.0),
        1,
    )


def batting_first_team(match: dict) -> str | None:
    winner = match.get("toss_winner")
    decision = str(match.get("toss_decision") or "").lower()
    if not winner:
        return None
    if decision.startswith("bat"):
        return winner
    if decision.startswith("bowl"):
        other = match.get("away_team") if winner == match.get("home_team") else match.get("home_team")
        return other
    return None


def build_players(intake: dict):
    from gl_engine.models import Player

    match = intake.get("match", {})
    rows = intake.get("players") or []
    errors = []
    if len(rows) != 22:
        errors.append(f"players must be exactly 22 (Playing XI both teams), got {len(rows)}")
    teams = Counter(r.get("team") for r in rows)
    if len(teams) != 2 or set(teams.values()) != {11}:
        errors.append(f"each team must have 11 players, got {dict(teams)}")

    expected = {match.get("home_team"), match.get("away_team")}
    if None in expected or len(expected) != 2 or set(teams) != expected:
        errors.append("Player teams must match the two fixture teams")
    if match.get("toss_winner") not in expected or batting_first_team(match) is None:
        errors.append("Valid toss winner and decision required")
    identities = [(str(r.get("team")), str(r.get("name") or "").strip().casefold()) for r in rows]
    if any(not name for _, name in identities) or len(set(identities)) != len(identities):
        errors.append("Player names must be nonempty and unique within each team")
    bat_first = batting_first_team(match)
    players, used_ids = [], set()
    for i, r in enumerate(rows, start=1):
        role = str(r.get("role") or "").upper()
        if role not in ROLE_BASE:
            errors.append(f"{r.get('name')}: role must be WK/BAT/AR/BOWL, got {r.get('role')!r}")
            role = "BAT"
        credits = float(r.get("credits") or 0)
        if credits <= 0:
            errors.append(f"{r.get('name')}: credits must be > 0")
        pid = slug(r.get("name", "?"), str(r.get("team") or "?"), i)
        if pid in used_ids:
            pid = f"{pid}-x"
        used_ids.add(pid)
        supplied = r.get("projected_points")
        pts = float(supplied) if supplied is not None else estimate_points({**r, "role": role})
        source = "supplied" if supplied is not None else "screenshot_derived_heuristic"
        # Mild, documented toss adjustment: batting-first batters +3%,
        # chasing team's bowlers +2% (dew/new-ball second-innings effect).
        if bat_first and r.get("team") == bat_first and role in ("WK", "BAT", "AR"):
            pts = round(pts * 1.03, 1)
        elif bat_first and r.get("team") != bat_first and role == "BOWL":
            pts = round(pts * 1.02, 1)
        # Venue adjustment from Stats screenshot (documented, gentle):
        # pace-friendly pitch -> bowlers up; low-scoring venue -> bowlers
        # relatively more valuable, batters down; batting paradise -> reverse.
        vs = match.get("venue_stats") or {}
        pitch = str(vs.get("pitch") or "").lower()
        avg = vs.get("avg_runs") or vs.get("avg_first_innings")
        if "pacer" in pitch or "pace" in pitch:
            if role == "BOWL":
                pts = round(pts * 1.05, 1)
        elif "spin" in pitch:
            if role == "BOWL":
                pts = round(pts * 1.03, 1)
            elif role == "AR":
                pts = round(pts * 1.02, 1)
        if avg is not None:
            if float(avg) < 150 and role in ("BAT", "WK"):
                pts = round(pts * 0.97, 1)
            elif float(avg) >= 175 and role in ("BAT", "WK"):
                pts = round(pts * 1.03, 1)
        players.append(Player(
            id=pid, name=str(r.get("name")), team=str(r.get("team")), role=role,
            credits=credits, batting_style=r.get("batting_style") or "RHB",
            batting_order_projected=int(r.get("batting_order") or 6),
            expected_overs=float(r.get("expected_overs") or 0.0),
            projected_points=pts, projection_source=source,
            projected_ownership=(float(r["sel_pct"]) if r.get("sel_pct") is not None else None),
            ownership_available=r.get("sel_pct") is not None,
            captain_percentage=(float(r["c_pct"]) if r.get("c_pct") is not None else None),
            vice_captain_percentage=(float(r["vc_pct"]) if r.get("vc_pct") is not None else None),
        ))
    return players, errors


def name_to_id(players, name):
    if not name:
        return None
    return next((p.id for p in players if p.name.strip().lower() == str(name).strip().lower()), None)


def run_top5(intake: dict, num_teams: int = 5) -> dict:
    from gl_engine.ortools_optimizer import ORToolsCricketOptimizer

    match = intake.get("match", {})
    spots = parse_spots(match.get("spots"))
    league = str(match.get("league_type") or "grand_league").lower().strip()
    # GL / Grand League / Mega League are the SAME contest type on Dream11.
    if league in ("gl", "grand_league", "grand league", "mega", "mega_league", "mega league"):
        league = "grand_league"
    if league == "h2h":
        league = "small_league"  # optimizer has no H2H mode; treat as small/chalk
    players, errors = build_players(intake)
    if errors:
        raise ValueError("Invalid intake:\n- " + "\n- ".join(errors))

    by_name = {p.name.strip().lower(): p.id for p in players}
    locked = [by_name[n.strip().lower()] for n in intake.get("locked") or [] if n.strip().lower() in by_name]
    excluded = [by_name[n.strip().lower()] for n in intake.get("excluded") or [] if n.strip().lower() in by_name]
    pref_c = name_to_id(players, intake.get("preferred_captain"))
    pref_vc = name_to_id(players, intake.get("preferred_vice_captain"))
    if intake.get("preferred_captain") and not pref_c:
        raise ValueError(f"preferred_captain not in XI: {intake['preferred_captain']}")
    if intake.get("preferred_vice_captain") and not pref_vc:
        raise ValueError(f"preferred_vice_captain not in XI: {intake['preferred_vice_captain']}")
    if pref_c and pref_vc and pref_c == pref_vc:
        raise ValueError("Captain and Vice-Captain must be different players")

    scenarios = None
    if pref_c or pref_vc:
        tpl = {"name": "User screenshot C/VC", "tag": "USER_CVC", "gl_potential": "User"}
        if pref_c:
            tpl["preferred_c"] = pref_c
        if pref_vc:
            tpl["preferred_vc"] = pref_vc
        scenarios = [tpl]

    if spots is not None and spots <= 10:
        diffs = 0
    elif spots is not None and spots <= 100:
        diffs = 1
    elif league == "small_league":
        diffs = 1
    else:
        diffs = 3

    low = float(intake.get("min_credits", 0))
    high = float(intake.get("max_credits", 100))
    if intake.get("exact_credits") is not None:
        low = high = float(intake["exact_credits"])
    if not (math.isfinite(low) and math.isfinite(high) and 0 <= low <= high <= 100):
        raise ValueError("Invalid credit range")
    opt = ORToolsCricketOptimizer(players)
    lineups = opt.generate_grand_league_portfolio(
        num_teams=num_teams, min_differentials_per_team=diffs,
        max_overlap_between_teams=int(intake.get("max_overlap", 8)),
        custom_scenarios=scenarios, spots=spots or 700000,
        min_credits=low, max_credits=high,
        venue_conditions={"name": match.get("venue", "")},
        risk_mode="BALANCED" if league == "small_league" else "HIGH_CEILING",
        overs=int(match.get("overs", 20)),
        locked_player_ids=locked, excluded_player_ids=excluded,
    )
    if not lineups:
        raise ValueError(
            f"No feasible XI within {low}-{high} credits under Dream11 role/team rules."
        )
    ranked = sorted(lineups, key=lambda l: l.projected_points, reverse=True)
    out = []
    for rank, l in enumerate(ranked, start=1):
        d = l.model_dump(mode="json")
        d["rank"] = rank
        out.append(d)
    return {
        "status": "success",
        "match": match,
        "spots_parsed": spots,
        "league_type_effective": league,
        "ranking_basis": "projected_points_desc (screenshot heuristic unless projected_points supplied)",
        "rank_one_claim": None,
        "calibrated_contest_probabilities": False,
        "teams_generated": len(out),
        "lineups": out,
    }


def render_md(result: dict) -> str:
    m = result["match"]
    lines = [
        f"# Top-{result['teams_generated']} — {m.get('home_team')} vs {m.get('away_team')}",
        f"Venue: {m.get('venue','')} | Toss: {m.get('toss_winner')} chose to {m.get('toss_decision')} "
        f"| League: {m.get('league_type')} | Spots: {result.get('spots_parsed')}",
        "> Ranking = our projected-points order, NOT a guaranteed Dream11 rank.",
        "",
    ]
    for l in result["lineups"]:
        lines.append(f"## Rank {l['rank']} — {l['projected_points']} proj pts | {l['total_credits']} Cr | C: {l['captain']['name']} | VC: {l['vice_captain']['name']}")
        by_role = {}
        for p in l["players"]:
            by_role.setdefault(p["role"], []).append(f"{p['name']} ({p['team']}, {p['credits']}Cr, Sel {p.get('projected_ownership')}%)")
        for role in ("WK", "BAT", "AR", "BOWL"):
            if by_role.get(role):
                lines.append(f"- **{role}:** " + ", ".join(by_role[role]))
        lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("intake", nargs="?", help="intake JSON filled from screenshot")
    ap.add_argument("--template", action="store_true", help="print intake template JSON")
    ap.add_argument("--teams", type=int, default=5, choices=range(1, 6))
    ap.add_argument("--out", help="write full JSON result here")
    ap.add_argument("--md", help="write readable Top-5 markdown here")
    args = ap.parse_args(argv)

    if args.template:
        print(json.dumps(TEMPLATE, indent=2))
        return 0
    if not args.intake:
        ap.error("give intake JSON path, or --template")
    intake = json.loads(Path(args.intake).read_text())
    try:
        result = run_top5(intake, num_teams=args.teams)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    md = render_md(result)
    print(md)
    out_path = Path(args.out) if args.out else Path(args.intake).with_suffix(".top5.json")
    out_path.write_text(json.dumps(result, indent=2, default=str))
    print(f"[full JSON: {out_path}]", file=sys.stderr)
    if args.md:
        Path(args.md).write_text(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
