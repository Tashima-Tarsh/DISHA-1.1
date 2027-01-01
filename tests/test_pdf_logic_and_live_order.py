"""Regression tests for PDF-proven C/VC, rotation, payout flatness & live batting order."""
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.cvc_portfolio_guard import (
    build_core_rotation_portfolio,
    compare_contest_top10_ranks,
    select_spot_portfolio,
)
from gl_engine.intelligence.live_order import (
    apply_confirmed_batting_order,
    validate_confirmed_batting_order,
)
from gl_engine.intelligence.pipeline import Fixture, Identity


def _softmax(row: np.ndarray) -> np.ndarray:
    e = np.exp(row - np.max(row))
    return e / e.sum()


def test_apply_confirmed_batting_order_moves_low_history_opener_to_slot_1():
    ids = [f"p{i}" for i in range(11)]
    # Historical logits wrongly put p0 around middle order (#5) and p4 at opener (#1).
    logits = np.full((11, 11), -2.5)
    for i in range(11):
        logits[i, i] = 1.0
    logits[0, :] = -2.5
    logits[0, 4] = 2.0  # stale middle-order history
    logits[4, :] = -2.5
    logits[4, 0] = 2.0  # stale opener history

    updated = apply_confirmed_batting_order(ids, logits, ["p0", "p1", "p2"], slot_confidence=0.92)
    probs_p0 = _softmax(updated[0])
    probs_p4 = _softmax(updated[4])
    exp_pos_p0 = float(np.sum(probs_p0 * np.arange(1, 12)))
    exp_pos_p4 = float(np.sum(probs_p4 * np.arange(1, 12)))

    assert probs_p0[0] == pytest.approx(0.92, abs=1e-4)
    assert exp_pos_p0 < 1.5
    assert float(np.sum(probs_p0[:3])) > 0.93
    # Displaced player p4 is pushed behind confirmed top 3
    assert float(np.sum(probs_p4[:3])) < 0.01
    assert exp_pos_p4 >= 3.9


def test_validate_confirmed_batting_order_rejects_duplicates_and_non_xi():
    xi = [f"p{i}" for i in range(11)]
    with pytest.raises(ValueError, match="unique"):
        validate_confirmed_batting_order(["p0", "p0"], xi)
    with pytest.raises(ValueError, match="non-XI"):
        validate_confirmed_batting_order(["p0", "outsider"], xi)


def test_fixture_validates_confirmed_batting_order():
    team_a = [Identity(id=f"a{i}", name=f"A{i}") for i in range(11)]
    team_b = [Identity(id=f"b{i}", name=f"B{i}") for i in range(11)]
    fx = Fixture(
        match_id="m_live_order_test",
        match_date="2027-01-02",
        gender="male",
        format="T20",
        venue="Perth Stadium",
        source="unit-test",
        team_a=team_a,
        team_b=team_b,
        confirmed_batting_order={"B": ["b7", "b0", "b2"]},
    )
    assert fx.confirmed_batting_order == {"B": ["b7", "b0", "b2"]}

    with pytest.raises(ValueError, match="confirmed_batting_order"):
        Fixture(
            match_id="m_bad_order",
            match_date="2027-01-02",
            gender="male",
            format="T20",
            venue="Perth Stadium",
            source="unit-test",
            team_a=team_a,
            team_b=team_b,
            confirmed_batting_order={"B": ["b0", "a0"]},
        )


def test_select_spot_portfolio_prefers_c_ge_vc_and_high_sel_captain_over_dog_c():
    cands = [
        # Inverted C% < VC% with low-sel dog as Captain (the exact historical user mistake)
        {
            "label": "INVERTED_DOG_C",
            "captain": "dog1",
            "vc": "anchor1",
            "captain_role": "BOWL",
            "vc_role": "AR",
            "c_pct": 1.2,
            "vc_pct": 8.0,
            "avg_sel_pct": 53.0,
            "sub20_count": 2,
            "sub10_count": 0,
            "chalk70_count": 4,
            "mean": 700,
            "std": 140,
            "p95": 1100,
            "max": 1260,
        },
        # PDF-aligned: high-Sel% player with low/mid C% >= VC%, dog sits in XI slot
        {
            "label": "PDF_ALIGNED_C",
            "captain": "anchor1",
            "vc": "pacer1",
            "captain_role": "AR",
            "vc_role": "BOWL",
            "c_pct": 6.5,
            "vc_pct": 3.5,
            "avg_sel_pct": 53.0,
            "sub20_count": 2,
            "sub10_count": 0,
            "chalk70_count": 4,
            "mean": 700,
            "std": 140,
            "p95": 1100,
            "max": 1260,
        },
    ]
    sel_map = {"dog1": 14.0, "anchor1": 74.0, "pacer1": 52.0}
    res = select_spot_portfolio(
        cands,
        130_000,
        portfolio_size=1,
        player_sel_map=sel_map,
        expected_overs={"dog1": 4.0, "anchor1": 3.5, "pacer1": 4.0},
    )
    assert res["selected"][0]["label"] == "PDF_ALIGNED_C"
    align = res["selected"][0]["pdf_cvc_alignment"]
    assert align["c_ge_vc"] is True
    assert align["dog_captain"] is False
    assert align["captain_sel_pct"] == 74.0


def test_build_core_rotation_portfolio_locks_core_and_rotates_cvc():
    core_xi = [f"p{i}" for i in range(11)]
    sel_map = {
        "p0": 82.0, "p1": 78.0, "p2": 75.0, "p3": 71.0,
        "p4": 62.0, "p5": 56.0, "p6": 48.0, "p7": 36.0,
        "p8": 28.0, "p9": 18.0, "p10": 14.0,  # p9, p10 are hidden dogs in XI slots
    }
    roles = {p: "AR" if i in (0, 1, 2) else ("BOWL" if i >= 7 else "BAT") for i, p in enumerate(core_xi)}
    overs = {p: 4.0 if i in (7, 8, 9) else (1.0 if i == 10 else 3.0) for i, p in enumerate(core_xi)}
    cvc_pairs = [
        {"captain": "p0", "vc": "p1", "c_pct": 18.0, "vc_pct": 12.0, "is_most_cloned_cvc": True, "mean": 730, "std": 140, "p95": 1150, "max": 1300},
        {"captain": "p0", "vc": "p4", "c_pct": 6.5, "vc_pct": 3.2, "mean": 720, "std": 145, "p95": 1140, "max": 1320},
        {"captain": "p0", "vc": "p7", "c_pct": 6.5, "vc_pct": 2.4, "mean": 715, "std": 145, "p95": 1135, "max": 1310},
        {"captain": "p10", "vc": "p0", "c_pct": 1.0, "vc_pct": 5.0, "mean": 725, "std": 145, "p95": 1160, "max": 1340},
        {"captain": "p1", "vc": "p8", "c_pct": 5.2, "vc_pct": 2.1, "mean": 710, "std": 140, "p95": 1120, "max": 1295},
        {"captain": "p7", "vc": "p4", "c_pct": 4.0, "vc_pct": 3.2, "mean": 705, "std": 142, "p95": 1110, "max": 1290},
    ]

    rot = build_core_rotation_portfolio(
        core_xi,
        cvc_pairs,
        130_000,
        portfolio_size=3,
        player_sel_map=sel_map,
        roles_map=roles,
        expected_overs=overs,
    )
    assert rot["mode"] == "CORE_LOCKED_CVC_ROTATION"
    assert rot["core_xi"] == core_xi
    assert rot["xi_dogs_sub20"] == ["p9", "p10"]
    assert len(rot["selected"]) == 3
    pairs = [(x["captain"], x["vc"]) for x in rot["selected"]]
    assert len(set(pairs)) == 3
    assert ("p0", "p1") not in pairs  # most-cloned trap rejected
    assert ("p10", "p0") not in pairs  # 1-over pure bowler captain rejected
    assert all(x["players"] == core_xi for x in rot["selected"])


def test_compare_contest_top10_ranks_uses_exact_ranks_1_to_10_only():
    ranked = compare_contest_top10_ranks(
        [
            {
                "label": "Mega_200k",
                "entry_fee_inr": 49,
                "spots": 200_000,
                "rank_1_to_10_prizes_inr": [1_200_000, 300_000, 125_000, 75_000, 50_000, 35_000, 25_000, 20_000, 15_000, 12_000],
            },
            {
                "label": "Mid_40k",
                "entry_fee_inr": 19,
                "spots": 40_000,
                "rank_1_to_10_prizes_inr": [100_000, 30_000, 15_000, 10_000, 7_000, 5_000, 4_000, 3_000, 2_500, 2_000],
            },
        ]
    )
    assert ranked[0]["label"] == "Mid_40k"
    assert ranked[0]["target_ranks"] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    assert ranked[0]["rank_1_to_10_odds_ratio"] == "10 in 40,000"
    assert ranked[0]["rank_1_prize_inr"] == 100_000.0
    assert ranked[0]["rank_10_prize_inr"] == 2_000.0
    assert ranked[1]["label"] == "Mega_200k"
    assert ranked[1]["rank_1_to_10_odds_ratio"] == "10 in 200,000"


def test_generated_field_evaluate_scores_reports_exact_ranks_1_to_10():
    from gl_engine.intelligence.generated_contest import GeneratedField

    # 12 synthetic opponent entries across a 15-player pool, 3 scenarios
    rosters = np.array([list(range(11)) for _ in range(12)], dtype=np.int16)
    captain = np.zeros(12, dtype=np.int64)
    vice = np.ones(12, dtype=np.int64)
    field = GeneratedField(rosters, captain, vice, 15)
    samples = np.ones((3, 15), dtype=float) * 10.0
    # Opponent score per scenario = 11*10 + 10 + 5 = 125.0
    # Target scores: scenario 0 -> 130 (Rank 1 solo), scenario 1 -> 125 (Rank 1 tied), scenario 2 -> 120 (Rank 13)
    res = field.evaluate_scores(samples, np.array([130.0, 125.0, 120.0]))
    assert res["exact_ranks_1_to_10"] == {
        "1": 2, "2": 0, "3": 0, "4": 0, "5": 0,
        "6": 0, "7": 0, "8": 0, "9": 0, "10": 0,
    }
    assert res["sole_first"] == 1
    assert res["tied_first"] == 1
    assert res["top_10"] == 2