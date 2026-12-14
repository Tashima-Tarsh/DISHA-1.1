import numpy as np
import pytest

from gl_engine.intelligence.lightgbm_adapter import LightGBMDeliveryAdapter
from gl_engine.intelligence.match_feature_state import MatchFeatureState
from intelligence_tests.test_lightgbm_adapter import Booster, artifact


def state():
    return MatchFeatureState("b", "p", {"venue_avg_runs_per_delivery": 1.2, "venue_wicket_rate": .02},
        {"team_wk_count": 1, "team_bat_count": 4, "team_ar_count": 2, "team_bowl_count": 4,
         "team_unknown_count": 0, "team_role_data_available": 1},
        {"opp_recent_batting_sr": 125, "opp_recent_bowling_economy": 8}, 1)


def test_snapshot_has_exact_schema_and_frozen_historical_features():
    s = state()
    first = s.snapshot("POWERPLAY")
    assert len(first) == 43
    assert first["bat_current_phase_sr"] == 0
    assert first["bowl_current_phase_economy"] == 0
    assert first["venue_avg_runs_per_delivery"] == 1.2
    assert first["team_bat_count"] == 4
    assert first["toss_advantage"] == 1


def test_delivery_snapshot_uses_actual_bowler_not_batter_bowling():
    from gl_engine.intelligence.match_feature_state import delivery_snapshot
    from training.delivery_features import empty_player_stat
    batter, bowler = state(), state()
    bowler.bowler = "actual-bowler"
    bowler.historical_bowler["bowling"]["deliveries"] = 12
    bowler.historical_bowler["bowling"]["runs_conceded"] = 18
    bowler.historical_bowler["bowling"]["phase_deliveries"]["POWERPLAY"] = 6
    bowler.historical_bowler["bowling"]["phase_runs_conceded"]["POWERPLAY"] = 6
    row = delivery_snapshot({"b": batter, "actual-bowler": bowler}, "b", "actual-bowler", "POWERPLAY")
    assert row["bowl_economy"] == 9
    assert row["bowl_current_phase_economy"] == 6
    assert row["bowl_matches_bowled"] == 0
    assert row["bat_current_phase_sr"] == 0


def test_adapter_accepts_only_pre_delivery_state():
    s = state()
    data = artifact()
    data["feature_names"] = list(s.snapshot("POWERPLAY"))
    names = data["feature_names"]
    class SchemaBooster(Booster):
        def feature_name(self):
            return names
    model = LightGBMDeliveryAdapter(data, booster=SchemaBooster())
    p = model.predict(s.snapshot("POWERPLAY"))
    q = model.predict(s.snapshot("POWERPLAY"))
    assert np.isclose(p.sum(), 1) and np.isclose(q.sum(), 1)
    np.testing.assert_array_equal(p, q)  # Deterministic stub isolates schema/state integration.
