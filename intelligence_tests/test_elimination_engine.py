"""Regression tests for Elimination & Unique-Contribution Engine and 4-Stage Match GL Formula."""
from gl_engine.intelligence.elimination_engine import (
    GLAsset,
    MatchPlayerInput,
    compute_elimination_ledger,
    evaluate_fade_to_trump_swap,
    field_multiplier,
    opportunity_index,
    run_elimination_audit_for_lineup,
    score_match_players,
    select_elimination_gl_xi,
)


def sample_assets():
    return [
        GLAsset("P1", "Chalk_Opener", "B", "BAT", 9.5, 0.78, 0.16, 0.12, 46, 108, 0.52, 0.34, True),
        GLAsset("P2", "Trump_Seamer", "A", "BOWL", 8.0, 0.22, 0.02, 0.03, 44, 122, 0.28, 0.46, True),
        GLAsset("P3", "Anchor_WK",    "A", "WK",  8.5, 0.74, 0.08, 0.10, 41, 96,  0.35, 0.30, True),
        GLAsset("P4", "Trump_No4",    "B", "BAT", 8.0, 0.19, 0.02, 0.02, 38, 112, 0.33, 0.41, True),
        GLAsset("P5", "Star_AR",      "A", "AR",  9.5, 0.86, 0.24, 0.18, 53, 126, 0.25, 0.48, True),
        GLAsset("P6", "Death_Bowl",   "A", "BOWL",9.0, 0.81, 0.09, 0.11, 48, 118, 0.27, 0.44, True),
        GLAsset("P7", "Mid_AR",       "B", "AR",  8.5, 0.58, 0.05, 0.07, 42, 98,  0.34, 0.32, True),
        GLAsset("P8", "Trump_Spin",   "A", "BOWL",8.0, 0.15, 0.01, 0.02, 37, 106, 0.30, 0.39, True),
        GLAsset("P9", "Opener_A",     "A", "BAT", 9.0, 0.84, 0.18, 0.14, 47, 110, 0.31, 0.37, True),
        GLAsset("P10","WK_B",         "B", "WK",  8.0, 0.49, 0.04, 0.05, 36, 88,  0.40, 0.27, True),
        GLAsset("P11","Bowl_B_Ace",   "B", "BOWL",8.5, 0.67, 0.06, 0.08, 43, 104, 0.36, 0.33, True),
        GLAsset("P12","Finisher_B",   "B", "BAT", 7.5, 0.12, 0.01, 0.01, 29, 82,  0.45, 0.25, True),
        GLAsset("P13","Bench_Trap",   "A", "BOWL",7.0, 0.06, 0.00, 0.00, 15, 42,  0.75, 0.06, False),
    ]


def test_elimination_selector_swap_and_ledger():
    assets = sample_assets()
    swap = evaluate_fade_to_trump_swap(assets[0], assets[1])
    assert swap.eliminated_field_share > 0
    assert swap.net_elimination_edge > 0

    xi, cap, vc = select_elimination_gl_xi(assets)
    assert len(xi) == 11
    assert cap.pid != vc.pid
    assert sum(p.credits for p in xi) <= 100.0
    ledger = compute_elimination_ledger(assets, {p.pid for p in xi}, cap.pid, vc.pid)
    assert len(ledger) == len(assets)
    assert any(r["status"].startswith("IN (2.0x)") for r in ledger)
    assert any(r["status"] == "FADED (OUT)" for r in ledger)


def test_four_stage_match_gl_formula():
    p1 = MatchPlayerInput("A1", "Opener", "A", "BAT", 9.0, 20.0, 2.0, 3.0, 1, 32.0, 0.0, 0.0, 0.0, 42.0, 28.0, 1.1, 1.1, 1.1, 0.25, 0.3)
    p2 = MatchPlayerInput("A2", "Bench",  "A", "BOWL", 7.0, 80.0, 15.0, 10.0, 10, 4.0, 1.0, 0.0, 0.0, 16.0, 10.0, 0.9, 0.9, 0.9, 0.65, -0.3)
    assert opportunity_index(p1) > opportunity_index(p2)
    assert field_multiplier(p2) > field_multiplier(p1)

    picks, fades = score_match_players([p1, p2])
    assert picks[0]["pid"] == "A1"
    assert fades[0]["pid"] == "A2"


def test_run_elimination_audit_bridge():
    rows = [
        {"id": a.pid, "name": a.name, "side": a.team, "role": a.role, "credits": a.credits,
         "ownership": a.own * 100, "captain_ownership": a.c_own * 100, "vice_ownership": a.vc_own * 100,
         "proj_mean": a.proj_mean}
        for a in sample_assets()
    ]
    report = {
        "top_hidden_gems": [{"id": "P2", "p50": 44, "p90": 122, "nonpositive_score_share": 0.28, "top_eleven_score_share_including_ties": 0.46}],
        "top_overselected_traps": [{"id": "P1", "p50": 46, "p90": 108, "nonpositive_score_share": 0.52, "top_eleven_score_share_including_ties": 0.34}],
    }
    res = run_elimination_audit_for_lineup(rows, report, {a.pid for a in sample_assets()[1:12]}, "P2", "P5")
    assert res is not None
    assert res["validated"] is False
    assert len(res["ledger"]) == len(rows)
