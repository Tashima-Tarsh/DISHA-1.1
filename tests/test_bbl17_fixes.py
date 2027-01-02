"""Regression tests proving every THU vs SCO (2027-01-02) & 17-BBL-match bug is fixed."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.cvc_portfolio_guard import (
    audit_captain_overs,
    build_core_rotation_portfolio,
    spot_size_profile,
    _pdf_cvc_alignment,
)
from gl_engine.intelligence.exact_beam_optimizer import (
    exact_multi_wk_beam_search,
    score_lineup_against_field,
)
from gl_engine.intelligence.preflight_gate import (
    enforce_matchday_preflight_gate,
    flag_sixth_bowler_short_innings_risk,
)


def test_bowling_allrounder_chris_green_not_banned_as_captain():
    # Pure tail-end #10 bowler with 2.0 ov avg stays BLOCKED:
    tail = audit_captain_overs("Pure Pacer", "BOWL", 2.0, batting_slot=10)
    assert tail["passed"] is False
    # Backward-compatible default (no batting_slot / AR flag) stays BLOCKED:
    legacy = audit_captain_overs("Chris Green", "BOWL", 1.5)
    assert legacy["passed"] is False
    # Bowling AR batting #5/#6 (Chris Green: 44+1/19 = 126 pts, 5/7 top winners!) PASSES:
    ar_slot = audit_captain_overs("Chris Green", "BOWL", 2.0, batting_slot=6)
    assert ar_slot["passed"] is True
    ar_flag = audit_captain_overs("Chris Green", "BOWL", 2.0, is_batting_allrounder=True)
    assert ar_flag["passed"] is True

    # Preflight gate matches!
    team_a = [f"a{i}" for i in range(11)]
    team_b = [f"b{i}" for i in range(11)]
    roles = {p: "BOWL" if i >= 8 else "BAT" for i, p in enumerate(team_a)}
    roles["a5"] = "BOWL"  # Chris Green tagged BOWL by Hero11, bats #6!
    res = enforce_matchday_preflight_gate(
        team_a_ids=team_a,
        team_b_ids=team_b,
        confirmed_batting_order={"A": ["a0", "a1", "a2"], "B": ["b0", "b1", "b2"]},
        roles_map=roles,
        captain="a5",
        captain_recent_overs=[4.0, 1.0, 1.0],
        captain_batting_slot=6,
        avg_sel_pct=64.6,  # THU_vs_REN real Rank #1 avg_sel!
    )
    assert res["status"] == "PREFLIGHT_GATE_PASSED"


def test_pdf_cvc_alignment_removed_chalk_bonus_and_dog_penalty():
    adj_chalk, info_chalk = _pdf_cvc_alignment(28.7, 1.25, 55.0, 88.3)
    adj_dog, info_dog = _pdf_cvc_alignment(0.44, 1.25, 55.0, 11.5)
    # No +12 chalk bonus vs -18 dog penalty (30-pt swing is GONE!)
    assert adj_chalk < 5.0
    assert adj_dog >= 0.0
    assert info_chalk["chalk_penalty"] == 0.0
    assert info_dog["chalk_penalty"] == 0.0


def test_core_rotation_reserves_high_c_low_vc_anchor_and_caps_captain_repeats():
    # Models THU vs SCO 2027-01-02 Rs49 Rank #1 Karthikjay (D Sams 24.74% x L Ferguson 3.38%)
    xi = ["D Sams", "L Ferguson", "C Green", "T Sangha", "M Beardman", "J Paris",
          "C Connolly", "M Gilkes", "T Boult", "S Billings", "C Bancroft"]
    sel = {"D Sams": 89.1, "L Ferguson": 60.7, "C Green": 74.3, "T Sangha": 11.5,
           "M Beardman": 48.4, "J Paris": 30.0, "C Connolly": 84.1, "M Gilkes": 69.1,
           "T Boult": 67.8, "S Billings": 54.3, "C Bancroft": 39.8}
    roles = {"D Sams": "AR", "L Ferguson": "BOWL", "C Green": "BOWL", "T Sangha": "BOWL",
             "M Beardman": "BOWL", "J Paris": "BOWL", "C Connolly": "AR", "M Gilkes": "WK",
             "T Boult": "BOWL", "S Billings": "WK", "C Bancroft": "BAT"}
    # Give D Sams massive mean so old code put D Sams on 5/5 teams!
    cands = [
        {"captain": "D Sams", "vc": "L Ferguson", "c_pct": 24.74, "vc_pct": 3.38, "mean": 820, "std": 150, "p95": 1120, "max": 1240},
        {"captain": "D Sams", "vc": "T Sangha", "c_pct": 24.74, "vc_pct": 0.58, "mean": 815, "std": 150, "p95": 1110, "max": 1230},
        {"captain": "D Sams", "vc": "M Beardman", "c_pct": 24.74, "vc_pct": 1.93, "mean": 814, "std": 150, "p95": 1105, "max": 1220},
        {"captain": "D Sams", "vc": "J Paris", "c_pct": 24.74, "vc_pct": 2.53, "mean": 812, "std": 150, "p95": 1100, "max": 1215},
        {"captain": "C Green", "vc": "J Paris", "c_pct": 4.16, "vc_pct": 2.53, "mean": 780, "std": 150, "p95": 1080, "max": 1200, "captain_batting_slot": 6},
        {"captain": "L Ferguson", "vc": "T Sangha", "c_pct": 1.56, "vc_pct": 0.58, "mean": 775, "std": 150, "p95": 1075, "max": 1195},
        {"captain": "M Beardman", "vc": "T Sangha", "c_pct": 0.99, "vc_pct": 0.58, "mean": 765, "std": 150, "p95": 1065, "max": 1190},
    ]
    rot = build_core_rotation_portfolio(
        xi, cands, 216_471,
        portfolio_size=5,
        player_sel_map=sel,
        roles_map=roles,
        expected_overs={"D Sams": 3.3, "C Green": 2.0, "L Ferguson": 3.4, "M Beardman": 3.9},
        max_captain_repeats=2,
        ensure_anchor_slot=True,
    )
    chosen = rot["selected"]
    assert len(chosen) == 5
    # Anchor pair (D Sams C x L Ferguson VC) IS present!
    assert any(t["captain"] == "D Sams" and t["vc"] == "L Ferguson" for t in chosen)
    # No captain monopolizes >2/5 teams!
    counts = {}
    for t in chosen:
        counts[t["captain"]] = counts.get(t["captain"], 0) + 1
    assert max(counts.values()) <= 2
    # Chris Green (batting_slot=6) was NOT rejected!
    assert any(t["captain"] == "C Green" for t in chosen)


def test_widened_spot_profile_covers_all_17_bbl_rank1_profiles():
    # Real BBL Rank #1 profiles spanning avgSel 32.0..64.6, s20 0..4, c70 1..7
    profiles = [
        (226_577, 52.4, 3, 5),
        (214_082, 36.6, 3, 2),
        (127_778, 64.5, 1, 6),
        (125_056, 48.0, 0, 2),
        (158_419, 32.0, 3, 1),
        (116_511, 64.6, 0, 5),
        (216_471, 57.2, 1, 3),  # Today's Karthikjay Rs49 #1!
        (160_000, 50.7, 2, 3),  # Today's User611633 Rs5 #1!
    ]
    for spots, avg_sel, s20, c70 in profiles:
        prof = spot_size_profile(spots)
        lo, hi = prof["avg_sel_band"]
        assert lo <= avg_sel <= hi, f"{spots}: avg_sel={avg_sel} outside {prof['avg_sel_band']}"
        assert s20 <= prof["max_sub20"], f"{spots}: s20={s20} > {prof['max_sub20']}"
        assert c70 >= prof["min_chalk70"], f"{spots}: c70={c70} < {prof['min_chalk70']}"


def test_exact_multi_wk_beam_search_recovers_2wk_rank1_xi():
    # Recreate THU vs SCO 22-player pool with actual 2-WK Karthikjay XI scoring highest!
    names = ["M Gilkes", "S Billings", "L Ferguson", "C Green", "T Sangha", "M Beardman",
             "D Sams", "J Paris", "C Connolly", "T Boult", "C Bancroft",
             "A Agar", "Z Crawley", "A Donald", "W Malajczuk", "H Burdon",
             "T Andrews", "A Turner", "M Marsh", "D Warner", "L Morris", "A Hardie"]
    roles = ["WK", "WK", "BOWL", "BOWL", "BOWL", "BOWL", "AR", "BOWL", "AR", "BOWL", "BAT",
             "AR", "BAT", "BAT", "AR", "BAT", "BOWL", "BAT", "AR", "BAT", "BOWL", "AR"]
    teams = ["THU", "THU", "THU", "THU", "THU", "SCO", "THU", "SCO", "SCO", "THU", "THU",
             "SCO", "SCO", "SCO", "SCO", "THU", "THU", "SCO", "SCO", "THU", "SCO", "SCO"]
    sel = [69.1, 54.3, 60.7, 74.3, 11.5, 48.4, 89.1, 30.0, 84.1, 67.8, 39.8,
           30.8, 14.5, 22.1, 21.8, 7.3, 21.0, 29.5, 85.0, 79.7, 83.4, 57.6]
    pts = np.array([[75, 56, 126, 126, 111, 91, 89, 86, 84, 60, 49,
                     62, 48, 35, 33, 25, 13, 11, 10, 10, 9, 8]], dtype=np.float32)
    sim = np.repeat(pts, 20, axis=0)
    results = exact_multi_wk_beam_search(
        sim, names=names, roles=roles, teams=teams, sel_pcts=sel,
        avg_sel_band=(32.0, 68.0), max_sub20=5, max_sub10=2, min_chalk70=1, max_chalk70=7,
        top_per_wk_bucket=40,
    )
    assert any(r["wk_count"] == 2 for r in results)
    assert any(r["wk_count"] == 1 for r in results)
    # Top 2-WK XI MUST include both M Gilkes & S Billings (exact Karthikjay shape)!
    top_2wk = [r for r in results if r["wk_count"] == 2][0]
    assert {"M Gilkes", "S Billings", "C Green", "L Ferguson", "T Sangha", "C Connolly"}.issubset(set(top_2wk["players"]))

    # Verify full-field scorer works accurately
    field = np.zeros((10, 22), dtype=np.float32)
    field[:, 11:22] = 1.0  # weak opponents
    sc = score_lineup_against_field(top_2wk["indices"], 2, 4, sim, field)
    assert sc["best_rank"] == 1
    assert sc["rank_1_hits"] == 20


def test_flag_sixth_bowler_short_innings_risk():
    res = flag_sixth_bowler_short_innings_risk(
        ["T Boult", "L Ferguson", "D Sams", "C Green", "T Sangha", "T Andrews"],
        primary_count=5,
    )
    assert res["zero_over_risk_flag"] is True
    assert res["sixth_plus_risk_bowlers"] == ["T Andrews"]
