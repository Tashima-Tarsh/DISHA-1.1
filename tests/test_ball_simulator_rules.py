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

def test_free_hit_with_dismissal_model_is_run_out_only():
    a, b = teams()
    sim = simulator(["NO_BALL", "WICKET"])
    sim.dismissal_model = type("Dismissals", (), {"conditional_probabilities": lambda self, *_: {
        "caught": 1.0, "run out": 0.0}})()
    sim.delivery_model = type("Delivery", (), {
        "__call__": lambda self, **kwargs: np.ones(len(OUTCOMES)),
        "dismissal_probabilities": lambda self, *args, **kwargs: {"run out": .1, "caught": .9}})()
    trace = {"dismissals": [], "deliveries": [], "bowling_overs": []}
    card = sim.simulate_innings(a, b, trace=trace)
    assert trace["dismissals"][0][-1] == "run out"
    assert sum(player["wickets"] for player in card.values()) == 0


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


@pytest.mark.parametrize("hit,needed,credited", [("3", 1, 1), ("3", 2, 2), ("2", 1, 1),
                                               ("4", 1, 4), ("6", 2, 6)])
def test_chase_stops_at_winning_run_except_for_boundaries(hit, needed, credited):
    a, b = teams()
    trace = {"bowling_overs": [], "dismissals": [], "deliveries": []}
    card = simulator(["1", hit]).simulate_innings(a, b, target=1 + needed, trace=trace)
    assert card["a1"]["runs"] == credited
    assert trace["runs"] == card["b0"]["conceded"] == 1 + credited
    assert trace["deliveries"][-1]["outcome"] == str(credited)
    assert trace["legal_balls"] == 2 and trace["ledger_verified"]


def test_replay_rejects_running_after_win():
    from gl_engine.intelligence.match_ledger import audit_innings
    a, b = teams()
    trace = {"bowling_overs": [], "dismissals": [], "deliveries": []}
    simulator(["3"]).simulate_innings(a, b, target=3, trace=trace)
    with pytest.raises(ValueError, match="winning run"):
        audit_innings(trace["deliveries"], [p["id"] for p in a], [p["id"] for p in b],
                      match_format="T20", target=1)


def test_sixth_ball_single_then_wicket_and_wide_finish():
    a, b = teams()
    trace = {"deliveries": []}
    simulator(["0"] * 5 + ["1", "WICKET", "WIDE"]).simulate_innings(a, b, target=2, trace=trace)
    assert trace["ledger_verified"] and trace["legal_balls"] == 7
    assert trace["dismissals"] == [[1, 7, "a0", "b1", 1]]
    assert trace["deliveries"][-1]["batter"] == "a2"


def test_misaligned_bowling_weights_cannot_silently_exclude_bowler():
    a, b = teams()
    b.extend({"id": f"b{i}"} for i in range(5, 11))
    opportunity = {"A": {"batting_logits": np.zeros((11, 11)), "bowling_weights": [1] * 5}}
    with pytest.raises(ValueError, match="bowling weights"):
        BallByBallGenerativeSimulator().simulate_match_samples(a, b, n_sims=1,
            bowling_attack_a=a[:6], bowling_attack_b=b[:5], opportunities=opportunity)


def test_bowling_weights_use_correct_innings_and_respect_workloads():
    a, b = teams()
    b.extend({"id": f"b{i}"} for i in range(5, 11))
    expected = {}
    import gl_engine.ball_simulator as module
    original_m21 = module.m21

    def record_schedule(weights, rng, *, overs, cap):
        schedule = original_m21(weights, rng, overs=overs, cap=cap)
        side = "B" if weights[0] == 1_000_000 else "A"
        expected[side] = [("a" if side == "A" else "b") + str(index) for index in schedule]
        return schedule

    module.m21 = record_schedule
    try:
        result = BallByBallGenerativeSimulator(seed=79).simulate_match_samples(
            a, b, n_sims=1, bowling_attack_a=a[:5], bowling_attack_b=b[:5],
            opportunities={
                "A": {"batting_logits": np.zeros((11, 11)), "bowling_weights": [1] * 5},
                "B": {"batting_logits": np.zeros((11, 11)), "bowling_weights": [1_000_000] + [1] * 4},
            })
    finally:
        module.m21 = original_m21
    first, second = result["traces"][0]
    for trace, attack, side in ((first, b[:5], "B"), (second, a[:5], "A")):
        assert {row[1] for row in trace["bowling_overs"]} <= {p["id"] for p in attack}
        assert [row[0] for row in trace["bowling_overs"]] == list(range(len(trace["bowling_overs"])))
        assert [row[1] for row in trace["bowling_overs"]] == expected[side][:len(trace["bowling_overs"])]
        assert all(a != b for (_, a, *_), (_, b, *_) in zip(trace["bowling_overs"], trace["bowling_overs"][1:]))
        assert all(sum(row[1] == p["id"] for row in trace["bowling_overs"]) <= 4 for p in attack)
    assert first["bowling_overs"][0][1] == "b0"


def test_spell_policy_takes_precedence_without_workload_schedule_rng_draws():
    a, b = teams()
    b.extend({"id": f"b{i}"} for i in range(5, 11))

    class Policy:
        def choose(self, ids, used, last, over, wickets, last_over, rng):
            return min((p for p in ids if p != last and used.get(p, 0) < 4),
                       key=lambda p: used.get(p, 0))

    import gl_engine.ball_simulator as module
    original_m21 = module.m21
    module.m21 = lambda *args, **kwargs: pytest.fail("spell_policy must own selection")
    try:
        result = BallByBallGenerativeSimulator(seed=79, spell_policy=Policy()).simulate_match_samples(
            a, b, n_sims=1, bowling_attack_a=a[:5], bowling_attack_b=b[:5],
            opportunities={"B": {"batting_logits": np.zeros((11, 11)), "bowling_weights": [1_000_000] + [1] * 4}})
    finally:
        module.m21 = original_m21
    assert result["traces"][0][0]["bowling_overs"][0][1] == "b0"


@pytest.mark.parametrize("weights", ([np.nan] + [1] * 4, [np.inf] + [1] * 4,
                                     [-np.inf] + [1] * 4, [-1] + [1] * 4))
@pytest.mark.parametrize("with_spell_policy", (False, True))
def test_weighted_bowling_rejects_invalid_values_before_rng(weights, with_spell_policy):
    a, b = teams()
    b.extend({"id": f"b{i}"} for i in range(5, 11))
    policy = type("Policy", (), {"choose": lambda *args: args[0][0]})() if with_spell_policy else None
    sim = BallByBallGenerativeSimulator(seed=79, spell_policy=policy)
    original_rng = sim.rng
    sim.rng = type("NoRandomOperations", (), {"__getattr__": lambda self, name: pytest.fail("RNG consumed before validation")})()
    with pytest.raises(ValueError, match="finite and nonnegative"):
        sim.simulate_match_samples(
            a, b, n_sims=1, bowling_attack_a=a[:5], bowling_attack_b=b[:5],
            opportunities={"B": {"batting_logits": np.zeros((11, 11)), "bowling_weights": weights}})
    sim.rng = original_rng


def test_seed_reproduces_joint_samples_and_monte_carlo_error():
    a, b = teams()
    b.extend({"id": f"b{i}"} for i in range(5, 11))
    def run(n):
        return BallByBallGenerativeSimulator(seed=79).simulate_match_samples(
            a, b, n_sims=n, bowling_attack_a=a[:5], bowling_attack_b=b[:5])
    result = run(4)
    np.testing.assert_array_equal(result["samples"], run(4)["samples"])
    np.testing.assert_allclose(result["mean_points_mcse"], result["samples"].std(axis=0, ddof=1) / 2)
    assert run(1)["mean_points_mcse"] is None
    weighted = lambda: BallByBallGenerativeSimulator(seed=79).simulate_match_samples(
        a, b, n_sims=2, bowling_attack_a=a[:5], bowling_attack_b=b[:5],
        opportunities={"B": {"batting_logits": np.zeros((11, 11)), "bowling_weights": [4, 3, 2, 1, 1]}})
    first = weighted()
    np.testing.assert_array_equal(first["samples"], weighted()["samples"])
    assert first["traces"] == weighted()["traces"]
