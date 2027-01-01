"""Regression tests for recency-weighted ceiling ranker, overs guard & chalk balance."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.ceiling_ranker import (
    chalk_balance_adjustment,
    recent_bowler_overs_guard,
    summarize_player_ceiling,
    validate_strict_pre_cutoff,
)
from gl_engine.intelligence.cvc_portfolio_guard import select_spot_portfolio


def test_ceiling_ranker_surfaces_explosive_boom_player_over_flat_mean():
    # Flat anchor: consistent 42 pts every match
    flat = summarize_player_ceiling([48, 46, 49, 47, 48, 46], [10, 20, 30, 40, 50, 60])
    # Boom player: lower average (38), massive variance ceiling (140, 120)
    boom = summarize_player_ceiling([6, 8, 12, 135, 5, 95], [10, 20, 30, 40, 50, 60])

    assert flat["mean"] > boom["mean"]
    assert boom["p95"] > flat["p95"]
    assert boom["ceiling_score"] > flat["ceiling_score"]
    assert boom["balanced_score"] > flat["balanced_score"]


def test_ceiling_ranker_upweights_recent_form():
    old_boom = summarize_player_ceiling([150, 10, 10, 10, 10], [450, 40, 30, 20, 10], half_life_days=90.0)
    new_boom = summarize_player_ceiling([10, 10, 10, 10, 150], [450, 40, 30, 20, 10], half_life_days=90.0)
    assert new_boom["mean"] > old_boom["mean"]
    assert new_boom["ceiling_score"] > old_boom["ceiling_score"]


def test_recent_bowler_overs_guard_blocks_under_3_overs_bowler():
    bad = recent_bowler_overs_guard([4.0, 2.0, 2.0, 3.0], min_mean_overs=3.0, min_window=3)
    assert bad["passed"] is False
    assert "RECENT_BOWLER_OVERS_LOW" in str(bad["reason"])

    good = recent_bowler_overs_guard([2.0, 4.0, 4.0, 4.0], min_mean_overs=3.0, min_window=3)
    assert good["passed"] is True
    assert good["recent_mean_overs"] == 4.0


def test_chalk_balance_adjustment_penalizes_over_64pct_avg_sel():
    assert chalk_balance_adjustment(52.0) == 0.0
    assert chalk_balance_adjustment(64.0) == 0.0
    assert chalk_balance_adjustment(74.0) == -20.0
    assert chalk_balance_adjustment(90.0) == -30.0


def test_strict_pre_cutoff_rejects_future_or_same_day_leakage():
    validate_strict_pre_cutoff(["2026-12-10", "2026-12-30"], "2026-12-31")
    with pytest.raises(ValueError, match="Future leakage"):
        validate_strict_pre_cutoff(["2026-12-30", "2026-12-31"], "2026-12-31")
    with pytest.raises(ValueError, match="no future leakage"):
        summarize_player_ceiling([50], [-1])


def test_select_spot_portfolio_does_not_penalize_c_lt_vc_when_ceiling_wins():
    # 5/15 BBL R1 winners had C% < VC% — ceiling MUST beat rigid C%>=VC% rule!
    cands = [
        {
            "label": "HIGHER_CEIL_C_LT_VC",
            "captain": "boom_pacer",
            "vc": "allrounder",
            "captain_role": "BOWL",
            "vc_role": "AR",
            "c_pct": 1.2,
            "vc_pct": 6.0,
            "avg_sel_pct": 54.0,
            "sub20_count": 2,
            "sub10_count": 0,
            "chalk70_count": 4,
            "mean": 700,
            "std": 150,
            "p95": 1180,
            "max": 1350,
        },
        {
            "label": "LOWER_CEIL_C_GE_VC",
            "captain": "safe_bat",
            "vc": "pacer2",
            "captain_role": "BAT",
            "vc_role": "BOWL",
            "c_pct": 6.5,
            "vc_pct": 3.0,
            "avg_sel_pct": 69.0,  # over-chalk XI!
            "sub20_count": 0,
            "sub10_count": 0,
            "chalk70_count": 6,
            "mean": 700,
            "std": 140,
            "p95": 1140,
            "max": 1300,
        },
    ]
    res = select_spot_portfolio(
        cands,
        200_000,
        portfolio_size=1,
        player_sel_map={"boom_pacer": 68.0, "safe_bat": 70.0},
        expected_overs={"boom_pacer": 4.0},
    )
    assert res["selected"][0]["label"] == "HIGHER_CEIL_C_LT_VC"
    assert res["selected"][0]["pdf_cvc_alignment"]["chalk_penalty"] == 0.0
    assert res["selected"][0]["pdf_cvc_alignment"]["score_adjustment"] >= 0.0


def test_calibrated_clone_divisor_does_not_let_weak_low_owned_beat_strong_stud():
    # Mirrors the real STR vs STA bug caught at alpha=1.0:
    # A 100-pt stronger stud with higher clone_prob MUST beat a weak low-owned pick.
    cands = [
        {
            "label": "STRONG_STUD",
            "captain": "stud",
            "vc": "allr",
            "captain_role": "BOWL",
            "vc_role": "AR",
            "c_pct": 6.0,
            "vc_pct": 4.5,
            "avg_sel_pct": 61.0,
            "sub20_count": 0,
            "sub10_count": 0,
            "chalk70_count": 4,
            "mean": 820,
            "std": 140,
            "p95": 1150,
            "max": 1300,
        },
        {
            "label": "WEAK_LOW_OWN",
            "captain": "weak",
            "vc": "allr",
            "captain_role": "BAT",
            "vc_role": "AR",
            "c_pct": 1.5,
            "vc_pct": 1.2,
            "avg_sel_pct": 61.0,
            "sub20_count": 0,
            "sub10_count": 0,
            "chalk70_count": 4,
            "mean": 720,
            "std": 140,
            "p95": 1050,
            "max": 1200,
        },
    ]
    res = select_spot_portfolio(
        cands,
        201_977,
        portfolio_size=1,
        player_sel_map={"stud": 75.0, "weak": 36.0},
        expected_overs={"stud": 4.0},
    )
    assert res["selected"][0]["label"] == "STRONG_STUD"
    # On equal projections, lower clone_prob still breaks the tie!
    cands[1]["mean"] = 820
    cands[1]["p95"] = 1150
    cands[1]["max"] = 1300
    cands[1]["captain_role"] = "AR"
    tie = select_spot_portfolio(
        cands,
        201_977,
        portfolio_size=1,
        player_sel_map={"stud": 75.0, "weak": 75.0},
        expected_overs={"stud": 4.0},
    )
    assert tie["selected"][0]["label"] == "WEAK_LOW_OWN"