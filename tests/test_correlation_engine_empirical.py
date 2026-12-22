"""Regression: hardcoded correlation coefficients removed; empirical only."""
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from gl_engine.correlation_engine import CorrelationEngine, get_correlation_engine

ROOT = Path(__file__).resolve().parent.parent
IDS = [f"p{i}" for i in range(22)]


def _samples():
    rng = np.random.default_rng(3)
    x = rng.normal(50, 10, size=(500, 22))
    x[:, 1] = x[:, 0] * 1.2 + rng.normal(0, 1, 500)   # strong positive pair
    x[:, 3] = -x[:, 2]                                  # opposition negative pair
    x[:, 5] = 7.0                                       # constant column
    return x


def _mi():
    players = {p: SimpleNamespace(player_id=p, player_name=p.upper(), team="A" if i < 11 else "B",
                                  role="BAT", expected_batting_position=i + 1, fantasy_points_std=10.0)
               for i, p in enumerate(IDS)}
    return SimpleNamespace(match_id="m1", players=players)


def test_no_hardcoded_coefficients_in_source():
    src = (ROOT / "gl_engine/correlation_engine.py").read_text()
    for token in ("0.45", "-0.20", "-0.35", "corr * 0.9", "utail * 0.8", "* 0.1,", "base_utd"):
        assert token not in src, token


def test_empirical_values():
    m = CorrelationEngine().build_correlation_matrix(_mi(), None, samples=_samples())
    assert len(m.correlations) == 231
    by = {(c.player_id_1, c.player_id_2): c for c in m.correlations}
    assert by[("p0", "p1")].pearson_correlation > 0.9
    assert by[("p2", "p3")].pearson_correlation < -0.99  # negative measured, not assumed
    assert by[("p0", "p5")].pearson_correlation is None  # constant -> undefined
    assert by[("p0", "p5")].rank_correlation is None
    c = by[("p0", "p1")]
    assert 0.5 <= (c.upper_tail_dependence or 0) <= 1.0
    assert c.joint_ceiling_probability > 0
    assert m.get_correlation("p1", "p0") == c.pearson_correlation
    assert m.data_quality < 1.0  # constant column pairs undefined


def test_fail_closed_without_samples():
    with pytest.raises(ValueError, match="Aligned simulation samples required"):
        CorrelationEngine().build_correlation_matrix(_mi(), None)


def test_simulation_results_adapter():
    x = _samples()
    results = [{p: float(x[r, i]) for i, p in enumerate(IDS)} for r in range(50)]
    m = CorrelationEngine().build_correlation_matrix(player_ids=IDS, simulation_results=results)
    assert m.correlations[0].player_id_1 == "p0"
    assert get_correlation_engine() is not None
