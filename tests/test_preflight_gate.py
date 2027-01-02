"""Regression tests for mandatory match-day preflight gate & recent batting-order trend."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.preflight_gate import (
    PreflightGateError,
    enforce_matchday_preflight_gate,
    infer_order_from_recent_matches,
    recent_batting_order_trend,
)


def test_recent_batting_order_trend_detects_promotion_and_top3():
    promo = recent_batting_order_trend([6, 5, 4, 2, 1])
    assert promo["last_slot"] == 1
    assert promo["is_recent_top3"] is True
    assert promo["trend"] == "PROMOTED"

    demoted = recent_batting_order_trend([1, 2, 3, 5, 6])
    assert demoted["last_slot"] == 6
    assert demoted["trend"] == "DEMOTED"


def test_infer_order_from_recent_matches_picks_actual_top3():
    xi = ["p0", "p1", "p2", "p3", "p4"]
    recent = {
        "p0": [5, 6, 5],
        "p1": [4, 2, 1],  # promoted opener
        "p2": [1, 1, 2],  # steady opener
        "p3": [3, 3, 3],  # steady #3
        "p4": [7, 8],
    }
    assert infer_order_from_recent_matches(xi, recent, top_k=3) == ["p1", "p2", "p3"]


def test_preflight_gate_passes_when_all_checks_clean():
    team_a = [f"a{i}" for i in range(11)]
    team_b = [f"b{i}" for i in range(11)]
    roles = {p: "BOWL" if (i % 11) >= 8 else "BAT" for i, p in enumerate(team_a + team_b)}
    res = enforce_matchday_preflight_gate(
        team_a_ids=team_a,
        team_b_ids=team_b,
        confirmed_batting_order={"A": ["a0", "a1", "a2"], "B": ["b0", "b1", "b2"]},
        opportunity_a={"bowler_ids": ["a8", "a9", "a10", "a5", "a6"]},
        opportunity_b={"bowler_ids": ["b8", "b9", "b10", "b5", "b6"]},
        roles_map=roles,
        captain="a8",
        captain_recent_overs=[4.0, 3.0, 4.0],
        history_dates=["2026-12-15", "2026-12-31"],
        fixture_date="2027-01-02",
        avg_sel_pct=54.0,
    )
    assert res["status"] == "PREFLIGHT_GATE_PASSED"
    assert res["target_ranks"] == [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_preflight_gate_blocks_missing_order_dropped_rookie_low_overs_and_chalk():
    team_a = [f"a{i}" for i in range(11)]
    team_b = [f"b{i}" for i in range(11)]
    roles = {"a8": "BOWL", "a9": "BOWL"}
    with pytest.raises(PreflightGateError) as exc:
        enforce_matchday_preflight_gate(
            team_a_ids=team_a,
            team_b_ids=team_b,
            confirmed_batting_order=None,
            opportunity_a={"bowler_ids": ["a8", "a5", "a6", "a7", "a4"]},  # a9 dropped!
            roles_map=roles,
            captain="a8",
            captain_recent_overs=[2.0, 2.0, 1.0],
            target_ranks=[1, 2, 3],  # incomplete, must be 1..10
            is_most_cloned_cvc=True,
            history_dates=["2027-01-02"],  # leakage!
            fixture_date="2027-01-02",
            avg_sel_pct=74.0,
        )
    msg = str(exc.value)
    assert "TARGET_MUST_BE_EXACT_RANKS_1_TO_10_NO_PERCENTAGES" in msg
    assert "Future leakage" in msg
    assert "MISSING_CONFIRMED_BATTING_ORDER_A_OR_B" in msg
    assert "DROPPED_BOWL_ROLE_A:a9" in msg
    assert "RECENT_BOWLER_OVERS_LOW" in msg
    assert "MOST_CLONED_CVC_TRAP_BLOCKED" in msg
    assert "XI_OVER_CHALK" in msg


def test_runtime_handler_forwards_strict_matchday_gate():
    from pathlib import Path
    src = Path("infra/aws/research_runtime_handler.py").read_text(encoding="utf-8")
    assert 'strict_matchday_gate=obj.get("strict_matchday_gate",False)' in src
    pipe = Path("gl_engine/intelligence/pipeline.py").read_text(encoding="utf-8")
    assert "if strict_matchday_gate or fixture.confirmed_batting_order is not None:" in pipe