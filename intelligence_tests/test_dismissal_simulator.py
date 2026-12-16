from collections import Counter

import pytest

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.event_model import EventPrior, ShrunkDismissalModel


def caught_model():
    model = ShrunkDismissalModel(Counter({"caught": 1}), {("POWERPLAY", None): Counter({"caught": 1})})
    model.conditional_probabilities = lambda phase, venue=None: {kind: float(kind == "caught") for kind in ("bowled", "caught", "caught and bowled", "lbw", "run out", "stumped", "hit wicket")}
    return model


def test_simulator_supports_dismissal_and_fielding_attribution():
    def fielding(request):
        assert request.dismissal == "caught"
        return request.fielding_team[0]
    simulator = BallByBallGenerativeSimulator(seed=3, dismissal_model=caught_model(), fielding_model=fielding)
    a = [{"id": f"a{i}", "name": f"a{i}"} for i in range(11)]
    b = [{"id": f"b{i}", "name": f"b{i}"} for i in range(11)]
    result = simulator.simulate_match_samples(a, b, n_sims=1, ledger_sink=lambda record: None)
    assert result["samples"].shape == (1, 22)
    assert sum(player.get("catches", 0) for player in result["player_stats"][0].values()) >= 1
    assert all(d[-1] == "caught" for pair in result["traces"] for trace in pair for d in trace["dismissals"])


def test_dismissal_accounting_does_not_depend_on_trace_records():
    model = ShrunkDismissalModel(Counter({"run out": 1}), {("POWERPLAY", None): Counter({"run out": 1})})
    model.conditional_probabilities = lambda phase, venue=None: {kind: float(kind == "run out") for kind in ("bowled", "caught", "caught and bowled", "lbw", "run out", "stumped", "hit wicket")}
    simulator = BallByBallGenerativeSimulator(seed=3, dismissal_model=model)
    a = [{"id": f"a{i}", "name": f"a{i}"} for i in range(11)]
    b = [{"id": f"b{i}", "name": f"b{i}"} for i in range(11)]
    result = simulator.simulate_innings(a, b, trace=None)
    assert sum(player["out"] for player in result.values()) > 0
    assert sum(player["wickets"] for player in result.values()) == 0


def test_per_innings_wicketkeeper_does_not_change_attack_membership():
    model = ShrunkDismissalModel(Counter({"stumped": 1}), {("POWERPLAY", None): Counter({"stumped": 1})})
    model.conditional_probabilities = lambda phase, venue=None: {kind: float(kind == "stumped") for kind in ("bowled", "caught", "caught and bowled", "lbw", "run out", "stumped", "hit wicket")}
    def fielding(request):
        return request.wicketkeeper
    a = [{"id": f"a{i}", "name": f"a{i}", "role": "WK" if i == 0 else "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "name": f"b{i}", "role": "WK" if i == 0 else "BAT"} for i in range(11)]
    simulator = BallByBallGenerativeSimulator(seed=3, dismissal_model=model, fielding_model=fielding, wicketkeeper="a0")
    result = simulator.simulate_match_samples(a, b, n_sims=1, bowling_attack_a=a[5:], bowling_attack_b=b[5:],
                                               wicketkeeper_b="b0", fielding_xi_a=[p["id"] for p in a], fielding_xi_b=[p["id"] for p in b])
    assert result["samples"].shape == (1, 22)


def test_legacy_simulator_remains_compatible_without_dismissal_model():
    simulator = BallByBallGenerativeSimulator(seed=3)
    a = [{"id": f"a{i}", "name": f"a{i}"} for i in range(11)]
    b = [{"id": f"b{i}", "name": f"b{i}"} for i in range(11)]
    result = simulator.simulate_match_samples(a, b, n_sims=1)
    assert result["samples"].shape == (1, 22)
    assert all(len(d) == 5 for pair in result["traces"] for trace in pair for d in trace["dismissals"])


def test_non_bowler_catch_credit_uses_full_fielding_xi():
    model = ShrunkDismissalModel(Counter({"caught": 1}), {("POWERPLAY", None): Counter({"caught": 1})})
    model.conditional_probabilities = lambda phase, venue=None: {kind: float(kind == "caught") for kind in ("bowled", "caught", "caught and bowled", "lbw", "run out", "stumped", "hit wicket")}
    a = [{"id": f"a{i}", "name": f"a{i}", "role": "BAT"} for i in range(11)]
    b = [{"id": f"b{i}", "name": f"b{i}", "role": "BAT"} for i in range(11)]
    result = BallByBallGenerativeSimulator(seed=3, dismissal_model=model, fielding_model=lambda request: request.fielding_xi[0]).simulate_match_samples(
        a, b, n_sims=1, bowling_attack_a=a[5:], bowling_attack_b=b[5:],
        fielding_xi_a=[p["id"] for p in a], fielding_xi_b=[p["id"] for p in b])
    assert result["player_stats"][0]["b0"]["catches"] > 0


def test_player_stat_dictionaries_are_available_without_audit_sink():
    simulator = BallByBallGenerativeSimulator(seed=3)
    a = [{"id": f"a{i}", "name": f"a{i}"} for i in range(11)]
    b = [{"id": f"b{i}", "name": f"b{i}"} for i in range(11)]
    result = simulator.simulate_match_samples(a, b, n_sims=2)
    assert len(result["player_stats"]) == 2
    audited = simulator.simulate_match_samples(a, b, n_sims=1, ledger_sink=lambda record: None)
    assert len(audited["player_stats"]) == 1
