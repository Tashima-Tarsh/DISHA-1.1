import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.cvc_portfolio_guard import (
    audit_captain_overs,
    select_spot_portfolio,
    spot_size_profile,
)


def test_spot_size_profiles_scale_tail_and_uniqueness():
    p50 = spot_size_profile(50_000, entry_fee_inr=19)
    p100 = spot_size_profile(100_000, entry_fee_inr=49)
    p500 = spot_size_profile(500_000, entry_fee_inr=5)

    assert p50["tier"] == "SMALL_MID"
    assert p100["tier"] == "MEGA_100K"
    assert p500["tier"] == "SUPER_MEGA_200K_PLUS"
    assert p50["z_tail"] < p100["z_tail"] < p500["z_tail"]
    assert p50["max_clone_prob"] > p100["max_clone_prob"] > p500["max_clone_prob"]
    assert p50["max_joint_cvc"] > p100["max_joint_cvc"] > p500["max_joint_cvc"]
    assert p50["max_sub10"] < p100["max_sub10"] < p500["max_sub10"]


def test_spot_size_profile_rejects_tiny_spots():
    with pytest.raises(ValueError):
        spot_size_profile(50)


def test_audit_captain_overs_blocks_part_time_bowler_captain():
    # Today's SCO vs THU lesson: Chris Green bowled 1 over as Captain
    bad = audit_captain_overs("Chris Green", "BOWL", 1.5)
    assert bad["passed"] is False
    assert "BOWLER_CAPTAIN_LOW_OVERS" in bad["reason"]

    ok_bowl = audit_captain_overs("Lockie Ferguson", "BOWL", 3.5)
    assert ok_bowl["passed"] is True

    ok_bat = audit_captain_overs("Matthew Gilkes", "WK", 0.0)
    assert ok_bat["passed"] is True


def test_select_spot_portfolio_ranks_ceiling_and_blocks_bad_captains():
    cands = [
        # Part-time bowler C (must be rejected!)
        {"label": "GREEN_C", "captain": "Chris Green", "vc": "Tanveer Sangha", "captain_role": "BOWL",
         "c_pct": 5.0, "vc_pct": 0.5, "avg_sel_pct": 55.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 5,
         "mean": 710, "std": 130, "p90": 950, "p95": 1050, "p98": 1150, "max": 1220},
        # High-ceiling 100k/5L candidate (lower mean than chalk, MUCH higher ceiling!)
        {"label": "CEIL_1", "captain": "Marizanne Kapp", "vc": "Chloe Tryon", "captain_role": "AR",
         "c_pct": 12.0, "vc_pct": 1.2, "avg_sel_pct": 51.0, "sub20_count": 2, "sub10_count": 1, "chalk70_count": 4,
         "mean": 680, "std": 150, "p90": 980, "p95": 1120, "p98": 1260, "max": 1340},
        # Safe low-ceiling chalk candidate (high mean, low std)
        {"label": "CHALK_MEAN", "captain": "Smriti Mandhana", "vc": "Shafali Verma", "captain_role": "BAT",
         "c_pct": 25.0, "vc_pct": 16.0, "avg_sel_pct": 66.0, "sub20_count": 0, "sub10_count": 0, "chalk70_count": 8,
         "mean": 760, "std": 80, "p90": 860, "p95": 890, "p98": 920, "max": 980},
        # Second unique ceiling candidate
        {"label": "CEIL_2", "captain": "Deepti Sharma", "vc": "Sune Luus", "captain_role": "AR",
         "c_pct": 8.0, "vc_pct": 1.5, "avg_sel_pct": 52.0, "sub20_count": 1, "sub10_count": 1, "chalk70_count": 5,
         "mean": 690, "std": 135, "p90": 960, "p95": 1080, "p98": 1200, "max": 1290},
    ]
    res_100k = select_spot_portfolio(
        cands, 100_000, portfolio_size=2, entry_fee_inr=49,
        expected_overs={"Chris Green": 1.5, "Lockie Ferguson": 3.5},
        target_cutoff=1200,
    )
    labels = [x["label"] for x in res_100k["selected"]]
    assert "GREEN_C" not in labels
    assert "CHALK_MEAN" not in labels
    assert labels == ["CEIL_1", "CEIL_2"]
    assert res_100k["spot_profile"]["tier"] == "MEGA_100K"
    assert res_100k["rejected_count"] >= 2

    res_500k = select_spot_portfolio(
        cands, 500_000, portfolio_size=2, entry_fee_inr=5,
        expected_overs={"Chris Green": 1.5},
        target_cutoff=1250,
    )
    assert res_500k["spot_profile"]["tier"] == "SUPER_MEGA_200K_PLUS"
    assert res_500k["spot_profile"]["ceiling_key"] == "p98"
    assert res_500k["spot_profile"]["z_tail"] > res_100k["spot_profile"]["z_tail"]


def test_audit_rank1_blueprint_flags_crowd_trap_and_passes_empirical_winner():
    from gl_engine.intelligence.cvc_portfolio_guard import audit_rank1_blueprint

    # SA-W vs IND-W 2nd T20I Rank #1: Kapp 17.5% / Tryon 1.13%, avgSel 47%, s20=1, s10=1, ch70=3
    winner = audit_rank1_blueprint(
        {"c_pct": 17.5, "vc_pct": 1.13, "avg_sel_pct": 47.0, "sub20_count": 1, "sub10_count": 1, "chalk70_count": 3},
        is_most_cloned_cvc=False,
    )
    assert winner["passed_count"] == 6
    assert winner["failed_rules"] == []

    # Crowded trap: Shafali 34.7% / Kapp 22.3%, avgSel 72%, 0 diff
    trap = audit_rank1_blueprint(
        {"c_pct": 34.7, "vc_pct": 22.3, "avg_sel_pct": 72.0, "sub20_count": 0, "sub10_count": 0, "chalk70_count": 7},
        is_most_cloned_cvc=True,
    )
    assert trap["passed_count"] == 2
    assert "not_most_cloned_cvc" in trap["failed_rules"]
    assert "vc_leverage_le_6pct" in trap["failed_rules"]
    assert "unique_joint_cvc_le_0_5pct" in trap["failed_rules"]


def test_select_spot_portfolio_enforces_bbl_232m_rules():
    cands = [
        # #1 most-cloned C/VC pair -> MUST be rejected (13/13 BBL R1 avoided it)
        {"label": "MOST_CLONED", "captain": "Matthew Short", "vc": "Ben Stokes",
         "captain_role": "AR", "vc_role": "AR", "same_team_cvc": False, "is_most_cloned_cvc": True,
         "c_pct": 8.0, "vc_pct": 5.0, "avg_sel_pct": 56.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 5,
         "mean": 720, "std": 140, "p95": 1150, "max": 1350, "credits": 89.0},
        # High-C with high-VC (>6%) -> MUST be rejected (3/3 high-C BBL R1 paired VC<=6%)
        {"label": "HIGH_C_HIGH_VC", "captain": "Jack Edwards", "vc": "Daniel Sams",
         "captain_role": "AR", "vc_role": "AR", "same_team_cvc": False,
         "c_pct": 14.0, "vc_pct": 9.5, "avg_sel_pct": 55.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 5,
         "mean": 710, "std": 145, "p95": 1140, "max": 1340, "credits": 88.5},
        # Pure BAT+BAT C/VC -> rejected when require_bowl_or_ar_cvc=True
        {"label": "BAT_BAT", "captain": "Chris Lynn", "vc": "Sam Harper",
         "captain_role": "BAT", "vc_role": "WK", "same_team_cvc": False,
         "c_pct": 4.0, "vc_pct": 2.0, "avg_sel_pct": 54.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 4,
         "mean": 700, "std": 145, "p95": 1130, "max": 1330, "credits": 88.0},
        # Low-chalk over-contrarian -> rejected when enforce_chalk_floor=True
        {"label": "LOW_CHALK", "captain": "Liam Scott", "vc": "Lloyd Pope",
         "captain_role": "AR", "vc_role": "BOWL", "same_team_cvc": True,
         "c_pct": 2.0, "vc_pct": 1.0, "avg_sel_pct": 46.0, "sub20_count": 2, "sub10_count": 1, "chalk70_count": 1,
         "mean": 690, "std": 145, "p95": 1120, "max": 1320, "credits": 87.0},
        # 3 strong SAME-team candidates (all slightly higher ceiling) + 1 strong CROSS-team candidate
        {"label": "SAME_1", "captain": "Glenn Maxwell", "vc": "Thomas Rogers",
         "captain_role": "AR", "vc_role": "BAT", "same_team_cvc": True,
         "c_pct": 6.0, "vc_pct": 3.5, "avg_sel_pct": 55.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 5,
         "mean": 705, "std": 142, "p95": 1120, "max": 1310, "credits": 89.0},
        {"label": "SAME_2", "captain": "Lance Morris", "vc": "Jhye Richardson",
         "captain_role": "BOWL", "vc_role": "BOWL", "same_team_cvc": True,
         "c_pct": 3.0, "vc_pct": 2.0, "avg_sel_pct": 57.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 5,
         "mean": 700, "std": 140, "p95": 1110, "max": 1300, "credits": 88.0},
        {"label": "SAME_3", "captain": "Marcus Stoinis", "vc": "Peter Siddle",
         "captain_role": "AR", "vc_role": "BOWL", "same_team_cvc": True,
         "c_pct": 5.0, "vc_pct": 1.5, "avg_sel_pct": 54.0, "sub20_count": 1, "sub10_count": 0, "chalk70_count": 4,
         "mean": 698, "std": 138, "p95": 1105, "max": 1295, "credits": 87.5},
        {"label": "CROSS_1", "captain": "Daniel Sams", "vc": "Haris Rauf",
         "captain_role": "AR", "vc_role": "BOWL", "same_team_cvc": False,
         "c_pct": 4.0, "vc_pct": 2.5, "avg_sel_pct": 54.0, "sub20_count": 2, "sub10_count": 0, "chalk70_count": 5,
         "mean": 690, "std": 136, "p95": 1090, "max": 1280, "credits": 88.5},
    ]
    res = select_spot_portfolio(
        cands, 100_000, portfolio_size=3, entry_fee_inr=49,
        enforce_chalk_floor=True, require_bowl_or_ar_cvc=True,
    )
    labels = [x["label"] for x in res["selected"]]
    assert "MOST_CLONED" not in labels
    assert "HIGH_C_HIGH_VC" not in labels
    assert "BAT_BAT" not in labels
    # Missing vc_role with BAT captain must NOT silently bypass require_bowl_or_ar_cvc
    missing_vc = select_spot_portfolio(
        [{"label": "BAT_NO_VC_ROLE", "captain": "Chris Lynn", "vc": "Sam Harper",
          "captain_role": "BAT", "c_pct": 4.0, "vc_pct": 2.0, "avg_sel_pct": 54.0,
          "sub20_count": 1, "sub10_count": 0, "chalk70_count": 4,
          "mean": 700, "std": 145, "p95": 1130, "max": 1330}],
        100_000, portfolio_size=1, require_bowl_or_ar_cvc=True,
    )
    assert missing_vc["selected"] == []
    assert "VC_ROLE_MISSING_FOR_BOWL_AR_CHECK" in missing_vc["rejected"][0]["rejected_reasons"][0]
    assert "LOW_CHALK" not in labels
    assert res["same_team_cvc_count"] == 2
    assert res["cross_team_cvc_count"] == 1
    assert "CROSS_1" in labels
    assert all(x["credits_sweet_spot"] is True for x in res["selected"])
    assert all(x["blueprint_score"] == "6/6" for x in res["selected"])


def test_audit_problem_constraints_catches_brittle_and_multi_miracle_configs():
    from gl_engine.intelligence.cvc_portfolio_guard import audit_problem_constraints

    ok = audit_problem_constraints(max_sub10_per_team=1)
    assert ok["passed"] is True
    assert ok["status"] == "OK"
    assert ok["flags"] == []

    # Reproduces the exact SA-W 3rd T20I failure mode
    bad = audit_problem_constraints(
        hard_same_team_cvc=True,
        hard_h2h_xi_veto=True,
        hard_cap_low_owned_bowler_cvc=True,
        rank_by_raw_mean=True,
        max_sub10_per_team=3,
    )
    assert bad["passed"] is False
    assert bad["status"] == "BLOCKED"
    codes = " ".join(bad["flags"])
    assert "BRITTLE_SAME_TEAM_LOCK" in codes
    assert "BRITTLE_H2H_VETO" in codes
    assert "WRONG_OPTIMIZATION_FUNCTION" in codes
    assert "MULTI_MIRACLE_RISK" in codes
    assert "OVER_CONSTRAINED_BRITTLE" in codes
