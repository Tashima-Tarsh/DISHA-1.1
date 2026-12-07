"""Deterministic simulator invariants; no live or historical inputs."""
import numpy as np
import pytest
from gl_engine.ball_simulator import BallByBallGenerativeSimulator, OUTCOMES

def teams():
    return ([{"id": f"a{i}"} for i in range(11)],
            [{"id": f"b{i}"} for i in range(5)])

class Scripted:
    def __init__(self, events):
        self.events = iter(events)
    def choice(self, outcomes, p):
        outcome = next(self.events, "0")
        assert p[outcomes.index(outcome)] > 0
        return outcome

def simulator(events):
    sim = BallByBallGenerativeSimulator()
    sim.rng = Scripted(events)
    sim._get_phase_base_probs = lambda *_: np.ones(len(OUTCOMES))
    return sim

def test_extras_do_not_consume_legal_deliveries():
    a,b = teams()
    card = simulator(["WIDE", "NO_BALL", "0"]).simulate_innings(a,b)
    assert sum(card[p["id"]]["legal_balls"] for p in b) == 120
    assert sum(card[p["id"]]["balls"] for p in a) == 120
    assert sum(card[p["id"]]["conceded"] for p in b) == 2
    assert all(card[p["id"]]["legal_balls"] == 24 for p in b)

def test_partial_over_and_chase_on_extra():
    a,b = teams()
    card = simulator(["1", "WIDE"]).simulate_innings(a,b,target=2)
    assert card["b0"]["legal_balls"] == 1
    assert card["b0"]["overs"] == 0.1
    assert card["b0"]["conceded"] == 2

def test_all_out_ten_distinct_dismissals():
    a,b = teams()
    card = simulator(["WICKET"] * 10).simulate_innings(a,b)
    assert sum(card[p["id"]]["out"] for p in a) == 10
    assert sum(card[p["id"]]["wickets"] for p in b) == 10
    assert sum(card[p["id"]]["legal_balls"] for p in b) == 10

def test_free_hit_excludes_bowler_credited_dismissal():
    a,b = teams()
    sim = simulator(["NO_BALL","WIDE","0"])
    class Check(Scripted):
        def choice(self,outcomes,p):
            outcome = super().choice(outcomes,p)
            if outcome in ("WIDE","0") and not getattr(self,"checked",False):
                assert p[outcomes.index("WICKET")] == 0
                if outcome == "0":
                    self.checked=True
            return outcome
    sim.rng=Check(["NO_BALL","WIDE","0"])
    sim.simulate_innings(a,b)
    assert sim.rng.checked

def test_invalid_bowling_attack():
    a,b=teams()
    with pytest.raises(ValueError):
        simulator([]).simulate_innings(a,b[:4])

def test_seeded_invariants():
    a,b=teams()
    sim=BallByBallGenerativeSimulator(seed=7)
    for _ in range(30):
        card=sim.simulate_innings(a,b)
        legal=sum(card[p["id"]]["legal_balls"] for p in b)
        wickets=sum(card[p["id"]]["wickets"] for p in b)
        assert legal <= 120 and (legal == 120 or wickets == 10)
        assert all(card[p["id"]]["legal_balls"] <= 24 for p in b)
        assert sum(card[p["id"]]["balls"] for p in a)==legal
        assert sum(card[p["id"]]["out"] for p in a)==wickets
        assert sum(card[p["id"]]["conceded"] for p in b)>=sum(card[p["id"]]["runs"] for p in a)

def test_completed_scoreless_overs_are_maidens_and_wicket_balls_are_dots():
    a, b = teams()
    card = simulator(["WICKET"] + ["0"] * 119).simulate_innings(a,b)
    assert sum(card[p["id"]]["maidens"] for p in b) == 20
    assert sum(card[p["id"]]["dots"] for p in b) == 120


def test_extra_prevents_maiden_and_partial_over_is_not_a_maiden():
    a,b = teams()
    card = simulator(["WIDE"] + ["0"] * 120).simulate_innings(a,b)
    assert sum(card[p["id"]]["maidens"] for p in b) == 19
    card = simulator(["1"]).simulate_innings(a,b,target=1)
    assert sum(card[p["id"]]["maidens"] for p in b) == 0
