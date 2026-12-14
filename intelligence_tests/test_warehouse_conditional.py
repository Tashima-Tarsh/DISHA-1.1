import numpy as np

from gl_engine.intelligence.warehouse_conditional import WarehouseConditionalModel


def test_warehouse_conditional_model_normalizes_and_uses_player_history():
    evidence = {"a": {"batting": {"deliveries": 100, "runs": 160, "dots": 20, "fours": 20, "sixes": 5, "dismissals": 5}}}

    model = WarehouseConditionalModel(evidence, np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    probabilities = model(batter_id="a", bowler_id="b", phase="POWERPLAY", legal_balls=0, runs=0, wickets=0, target=None, free_hit=False, venue="V", innings=1)
    assert np.isclose(probabilities.sum(), 1)
    assert probabilities[6] > 0
    other = WarehouseConditionalModel({}, np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    assert np.array_equal(other(batter_id="missing", bowler_id="b", phase="POWERPLAY", legal_balls=0, runs=0, wickets=0, target=None, free_hit=False, venue="V", innings=1), other.global_probabilities)
