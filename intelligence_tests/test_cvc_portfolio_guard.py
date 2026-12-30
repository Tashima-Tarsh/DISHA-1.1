"""Tests for joint C/VC crowding, stale pre-toss ownership, and portfolio anchor guard."""
from gl_engine.intelligence.cvc_portfolio_guard import (
    audit_portfolio_cvc_anchors,
    classify_joint_crowding,
    estimate_joint_cvc_probability,
    flag_stale_pretoss_ownership,
    format_locked_entry_card,
)


def test_joint_cvc_beats_additive_on_real_saw_indw_pairs():
    """Real Rs49 PDF proof: M Kapp (17.50% C) x C Tryon (1.13% VC) = 0.2417% (716 teams),
    rarer than N Sharma (1.43% C) x S Verma (14.37% VC) = 0.2707% (802 teams)."""
    kapp_tryon = estimate_joint_cvc_probability(0.1750, 0.0113)
    sharma_verma = estimate_joint_cvc_probability(0.0143, 0.1437)
    chalk_trap = estimate_joint_cvc_probability(0.3601, 0.2292)

    assert kapp_tryon["joint_probability"] < sharma_verma["joint_probability"]
    assert kapp_tryon["crowding_tier"] == "UNIQUE_LE_0_5PCT"
    assert chalk_trap["crowding_tier"] == "HARD_AVOID_GT_5PCT"
    # Additive mass wrongly ranked Kapp/Tryon as MORE crowded than Sharma/Verma:
    assert kapp_tryon["additive_mass"] > sharma_verma["additive_mass"]


def test_observed_pair_override_computes_exact_lift():
    res = estimate_joint_cvc_probability(0.1750, 0.0113, observed_pair_prob=0.002417)
    assert res["source"] == "OBSERVED_CONDITIONAL_PAIR"
    assert abs(res["joint_pct"] - 0.2417) < 1e-4
    assert 1.15 < res["corr_lift"] < 1.30
    assert classify_joint_crowding(0.002417) == "UNIQUE_LE_0_5PCT"


def test_flag_stale_pretoss_ownership_catches_luus_and_naidu():
    res = flag_stale_pretoss_ownership([
        {"name": "Sune Luus", "sel_pct": 0.80, "confirmed_xi": True, "ownership_captured_post_toss": False},
        {"name": "Seshnie Naidu", "sel_pct": 0.15, "confirmed_xi": True, "ownership_captured_post_toss": False},
        {"name": "Chloe Tryon", "sel_pct": 14.8, "confirmed_xi": True, "ownership_captured_post_toss": False},
        {"name": "Yasmeen Khan", "sel_pct": 5.12, "confirmed_xi": True, "ownership_captured_post_toss": True},
    ])
    names = [p["name"] for p in res["flagged"]]
    assert names == ["Sune Luus", "Seshnie Naidu"]
    assert res["safe_for_leverage_labeling"] is False


def test_audit_portfolio_cvc_anchors_blocks_lockout_and_passes_anchor_pair():
    c_pct = {"Marizanne Kapp": 17.5, "Chloe Tryon": 0.6, "Nandani Sharma": 1.4, "Deepti Sharma": 3.9, "Sune Luus": 3.7}
    vc_pct = {"Marizanne Kapp": 22.9, "Chloe Tryon": 1.1, "Shafali Verma": 14.4, "Shree Charani": 2.3, "Deepti Sharma": 5.7}
    bad = [
        {"label": "T1", "captain": "Nandani Sharma", "vc": "Shafali Verma"},
        {"label": "T2", "captain": "Sune Luus", "vc": "Chloe Tryon"},
        {"label": "T3", "captain": "Deepti Sharma", "vc": "Shree Charani"},
    ]
    r_bad = audit_portfolio_cvc_anchors(bad, ["Marizanne Kapp", "Amanjot Kaur"], vc_pct, c_pct)
    assert r_bad["passed"] is False
    assert "ANCHOR_LOCKOUT_ALL_TEAMS" in r_bad["issues"][0]

    good = bad + [{"label": "T4", "captain": "Marizanne Kapp", "vc": "Chloe Tryon"}]
    r_good = audit_portfolio_cvc_anchors(good, ["Marizanne Kapp", "Amanjot Kaur"], vc_pct, c_pct)
    assert r_good["passed"] is True
    assert len(r_good["anchor_c_low_vc_pairs"]) == 1


def test_format_locked_entry_card_deterministic_and_grouped():
    team = {
        "label": "SA_T1",
        "captain": "Marizanne Kapp",
        "vc": "Chloe Tryon",
        "players": [
            "Yasmeen Khan", "Smriti Mandhana", "Jemimah Rodrigues",
            "Marizanne Kapp", "Chloe Tryon", "Amanjot Kaur", "Sune Luus", "Shafali Verma",
            "Prema Rawat", "Shree Charani", "Nandani Sharma",
        ],
        "roles_map": {
            "Yasmeen Khan": "WK",
            "Smriti Mandhana": "BAT", "Jemimah Rodrigues": "BAT",
            "Marizanne Kapp": "AR", "Chloe Tryon": "AR", "Amanjot Kaur": "AR", "Sune Luus": "AR", "Shafali Verma": "AR",
            "Prema Rawat": "BOWL", "Shree Charani": "BOWL", "Nandani Sharma": "BOWL",
        },
    }
    card = format_locked_entry_card(team)
    assert "Marizanne Kapp (C)" in card["text"]
    assert "Chloe Tryon (VC)" in card["text"]
    assert len(card["sha16"]) == 16
    assert card["sha16"] == format_locked_entry_card(team)["sha16"]


def test_duplication_model_v3_packaged_and_scores_real_pairs():
    from gl_engine.intelligence.cvc_portfolio_guard import (
        hero11_contest_models_summary,
        score_team_duplication_v3,
    )
    summary = hero11_contest_models_summary()
    assert summary["duplication_model"]["contests"] == 20
    assert summary["duplication_model"]["real_teams"] > 4_800_000
    assert summary["duplication_model"]["lomo_auc"] >= 0.895
    assert summary["rank_calibrator"]["top10_lomo_auc"] >= 0.75

    # M Kapp x C Tryon (unique winner) must have far lower clone risk than Shafali x Kapp chalk trap
    winner = score_team_duplication_v3(0.1750, 0.0113, 0.47, 1, 1, 2, 298623)
    chalk = score_team_duplication_v3(0.3601, 0.2292, 0.68, 0, 0, 6, 298623)
    assert winner["clone_probability"] < chalk["clone_probability"]
    assert winner["joint_cvc_crowding"]["crowding_tier"] == "UNIQUE_LE_0_5PCT"
    assert chalk["joint_cvc_crowding"]["crowding_tier"] == "HARD_AVOID_GT_5PCT"
