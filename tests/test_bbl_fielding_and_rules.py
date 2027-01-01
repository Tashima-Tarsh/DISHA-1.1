"""Tests for BBL empirical fielding and handedness rules (R032-R035, R071-R082)."""
from types import SimpleNamespace

import numpy as np
import pytest

from gl_engine.intelligence.bbl_fielding import (
    build_bbl_fielding_model,
    fit_catch_rates,
    summarize_phase_dismissals,
)
from gl_engine.intelligence.bbl_handedness_rules import (
    batter_hand,
    bowler_category,
    matchup_category,
    opening_pair_handedness,
)


def test_fit_catch_rates_shrinks_small_samples():
    rates, pop = fit_catch_rates({"wk": 80, "rookie": 2}, {"wk": 100, "rookie": 2}, strength=10.0)
    assert pop == pytest.approx(82 / 102)
    # Rookie with 2/2 raw rate must shrink sharply toward population prior
    assert pop < rates["rookie"] < 1.0
    assert abs(rates["rookie"] - pop) < 0.05
    # Large-sample keeper stays anchored near observed 0.80 rate
    assert rates["wk"] == pytest.approx(0.80, abs=0.01)


def test_fit_catch_rates_rejects_negative_strength():
    with pytest.raises(ValueError):
        fit_catch_rates({"a": 1}, {"a": 1}, strength=-1.0)


def test_bbl_fielding_model_contracts():
    rates = {"wk": 0.85, "mid": 0.45, "tail": 0.25}
    fn = build_bbl_fielding_model(rates, pop_rate=0.37, rng=np.random.default_rng(7))
    assert fn(SimpleNamespace(dismissal="stumped", wicketkeeper="wk", fielding_xi=["wk", "mid"])) == "wk"
    assert fn(SimpleNamespace(dismissal="run out", wicketkeeper="wk", fielding_xi=["wk", "mid"])) is None
    draws = [
        fn(SimpleNamespace(dismissal="caught", wicketkeeper="wk", fielding_xi=["wk", "mid", "tail"]))
        for _ in range(300)
    ]
    assert set(draws) <= {"wk", "mid", "tail"}
    assert draws.count("wk") > draws.count("tail")


def test_summarize_phase_dismissals():
    out = summarize_phase_dismissals([("PP", "caught"), ("PP", "caught"), ("DEATH", "run out")])
    assert out == {"DEATH": {"run out": 1}, "PP": {"caught": 2}}


def test_handedness_rules_r032_r035_and_r071_r082():
    assert batter_hand("Left Handed Bat") == "LHB"
    assert batter_hand("Right Handed Bat") == "RHB"
    assert batter_hand("") is None

    assert bowler_category("Left-arm fast-medium") == "L_PACE"
    assert bowler_category("Right-arm fast") == "R_PACE"
    assert bowler_category("Left-arm orthodox") == "L_SPIN"
    assert bowler_category("Right-arm legbreak") == "R_SPIN"
    assert bowler_category(None) is None

    assert opening_pair_handedness("Left Handed Bat", "Right Handed Bat") == "LHB-RHB"
    assert opening_pair_handedness("Right Handed Bat", "Left Handed Bat") == "LHB-RHB"
    assert opening_pair_handedness("Left Handed Bat", "Left Handed Bat") == "LHB-LHB"
    assert opening_pair_handedness("Right Handed Bat", "Right Handed Bat") == "RHB-RHB"
    assert opening_pair_handedness("Right Handed Bat", None) is None

    assert matchup_category("Left Handed Bat", "Left-arm fast") == "LHB_vs_L_PACE"
    assert matchup_category("Right Handed Bat", "Right-arm legbreak") == "RHB_vs_R_SPIN"
    assert matchup_category("Right Handed Bat", "") is None
