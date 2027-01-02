"""Regression tests for collection-level ownership scaling, role bounds, and 1-WK anti-chalk beam."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.cvc_portfolio_guard import (
    _normalize_sel_pct_map,
    build_core_rotation_portfolio,
)
from gl_engine.intelligence.exact_beam_optimizer import exact_multi_wk_beam_search


def test_normalize_sel_pct_map_never_inflates_sub_one_percent_player():
    pct = _normalize_sel_pct_map({"D Sams": 89.1, "T Sangha": 0.44, "A Agar": 0.91})
    assert pct["D Sams"] == 89.1
    assert pct["T Sangha"] == 0.44
    assert pct["A Agar"] == 0.91

    frac = _normalize_sel_pct_map({"D Sams": 0.891, "T Sangha": 0.0044, "A Agar": 0.0091})
    assert abs(frac["D Sams"] - 89.1) < 1e-6
    assert abs(frac["T Sangha"] - 0.44) < 1e-6
    assert abs(frac["A Agar"] - 0.91) < 1e-6


def test_core_rotation_keeps_sub_one_percent_player_as_sub20_dog():
    xi = ["D Sams", "L Ferguson", "C Green", "T Sangha", "M Beardman", "J Paris",
          "C Connolly", "M Gilkes", "T Boult", "S Billings", "C Bancroft"]
    sel = {"D Sams": 89.1, "L Ferguson": 60.7, "C Green": 74.3, "T Sangha": 0.44,
           "M Beardman": 48.4, "J Paris": 30.0, "C Connolly": 84.1, "M Gilkes": 69.1,
           "T Boult": 67.8, "S Billings": 54.3, "C Bancroft": 39.8}
    roles = {"D Sams": "AR", "L Ferguson": "BOWL", "C Green": "BOWL", "T Sangha": "BOWL",
             "M Beardman": "BOWL", "J Paris": "BOWL", "C Connolly": "AR", "M Gilkes": "WK",
             "T Boult": "BOWL", "S Billings": "WK", "C Bancroft": "BAT"}
    cands = [
        {"captain": "D Sams", "vc": "T Sangha", "c_pct": 24.74, "vc_pct": 0.44, "mean": 810, "std": 140, "p95": 1100},
        {"captain": "C Green", "vc": "J Paris", "c_pct": 4.16, "vc_pct": 2.53, "mean": 790, "std": 140, "p95": 1080, "captain_batting_slot": 6},
    ]
    res = build_core_rotation_portfolio(xi, cands, 216_471, portfolio_size=2, player_sel_map=sel, roles_map=roles)
    # T Sangha (0.44%) MUST stay in xi_dogs_sub20 (old bug turned him into 44.0%!).
    assert "T Sangha" in res["xi_dogs_sub20"]


def test_beam_search_preserves_sub1pct_and_enforces_role_bounds_and_1wk_antichalk():
    names = ["M Gilkes", "S Billings", "L Ferguson", "C Green", "T Sangha", "M Beardman",
             "D Sams", "J Paris", "C Connolly", "T Boult", "C Bancroft",
             "A Agar", "Z Crawley", "A Donald", "W Malajczuk", "H Burdon"]
    roles = ["WK", "WK", "BOWL", "BOWL", "BOWL", "BOWL", "AR", "BOWL", "AR", "BOWL", "BAT",
             "AR", "BAT", "BAT", "AR", "BAT"]
    teams = ["THU", "THU", "THU", "THU", "THU", "SCO", "THU", "SCO", "SCO", "THU", "THU",
             "SCO", "SCO", "SCO", "SCO", "THU"]
    # T Sangha is 0.44% and A Agar is 0.91% inside a 0..100 percentage list!
    sel = [69.1, 54.3, 60.7, 74.3, 0.44, 48.4, 89.1, 30.0, 84.1, 67.8, 39.8,
           0.91, 14.5, 22.1, 21.8, 7.3]
    pts = np.array([[75, 56, 126, 126, 111, 91, 89, 86, 84, 60, 49,
                     62, 48, 35, 33, 25]], dtype=np.float32)
    sim = np.repeat(pts, 10, axis=0)
    results = exact_multi_wk_beam_search(
        sim, names=names, roles=roles, teams=teams, sel_pcts=sel,
        avg_sel_band=(30.0, 68.0), max_sub20=5, max_sub10=3, min_chalk70=1, max_chalk70=7,
        top_per_wk_bucket=40,
    )
    assert len(results) > 0
    for r in results:
        idx = r["indices"]
        counts = {role: sum(1 for i in idx if roles[i] == role) for role in ("WK", "BAT", "AR", "BOWL")}
        assert all(v >= 1 for v in counts.values()), f"Illegal role count in {r['players']}: {counts}"
    # Every XI containing T Sangha must count him as sub10 (>=1)!
    with_sangha = [r for r in results if "T Sangha" in r["players"]]
    assert with_sangha
    assert all(r["sub10_count"] >= 1 for r in with_sangha)
    # Anti-chalk 1-WK branch must also exist!
    assert any(r["wk_count"] == 1 and "D Sams" not in r["players"] for r in results)
