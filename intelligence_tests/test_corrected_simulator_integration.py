import numpy as np
import pytest

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.lightgbm_adapter import LightGBMDeliveryAdapter
from intelligence_tests.test_lightgbm_adapter import Booster, artifact
from intelligence_tests.test_match_feature_state import state


def players(prefix, count=11):
    return [{"id": f"{prefix}{i}", "name": f"{prefix}{i}"} for i in range(count)]


def states():
    result = {}
    for prefix in ("a", "b"):
        for i in range(11):
            s = state()
            s.batter = f"{prefix}{i}"
            s.bowler = f"{prefix}{i}"
            result[s.batter] = s
    return result


def corrected_model():
    data = artifact()
    names = list(state().snapshot("POWERPLAY"))
    data["feature_names"] = names
    class SchemaBooster(Booster):
        def feature_name(self):
            return names
    return LightGBMDeliveryAdapter(data, booster=SchemaBooster())


def test_corrected_adapter_runs_joint_simulator_with_pre_match_states():
    model = corrected_model()
    simulator = BallByBallGenerativeSimulator(seed=5, delivery_model=model)
    a, b = players("a"), players("b")
    feature_states = states()
    result = simulator.simulate_match_samples(a, b, n_sims=1, feature_states=feature_states)
    assert result["samples"].shape == (1, 22)
    assert result["status"] == "RESEARCH_UNCALIBRATED"
    assert all(s.snapshot("POWERPLAY")["bat_deliveries_faced"] == 0
               and s.snapshot("POWERPLAY")["bowl_deliveries_bowled"] == 0
               for s in feature_states.values())
    result2 = BallByBallGenerativeSimulator(seed=5, delivery_model=model).simulate_match_samples(a, b, n_sims=1, feature_states=feature_states)
    np.testing.assert_array_equal(result["samples"], result2["samples"])


def test_corrected_adapter_requires_complete_feature_states():
    model = corrected_model()
    simulator = BallByBallGenerativeSimulator(seed=5, delivery_model=model)
    with pytest.raises(ValueError, match="feature states"):
        simulator.simulate_innings(players("a"), players("b")[:5])
