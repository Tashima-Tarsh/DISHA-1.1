"""Regression: result labels follow batting-first and chasing side scores."""
import pytest
from gl_engine.ball_simulator import BallByBallGenerativeSimulator

@pytest.mark.parametrize("second, expected", [(121, "B"), (120, "TIE"), (119, "A")])
def test_match_result_follows_runs(monkeypatch, second, expected):
    sim = BallByBallGenerativeSimulator()
    a = [{"id": f"a{i}"} for i in range(11)]
    b = [{"id": f"b{i}"} for i in range(11)]
    def innings(side, attack, target=None, trace=None, **kwargs):
        trace.update(runs=120 if target is None else second, wickets=0)
        return {}
    monkeypatch.setattr(sim, "simulate_innings", innings)
    result = sim.simulate_match_samples(a, b, n_sims=1)
    assert result["team_totals"] == {"A": [120], "B": [second]}
    assert result["winners"] == [expected]
