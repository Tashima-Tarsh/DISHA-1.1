"""Chronological training and inference for coherent compound deliveries."""
import math

import pytest

from gl_engine.intelligence.joint_delivery_model import (
    JointDeliveryModel,
    extract_training_rows,
    joint_brier,
)


def delivery(batter="Alice", non="Aaron", bowler="Bob", runs=0, extras=None, wickets=None):
    extras = extras or {}
    return {
        "batter": batter, "non_striker": non, "bowler": bowler,
        "runs": {"batter": runs, "extras": sum(extras.values()), "total": runs + sum(extras.values())},
        "extras": extras, "wickets": wickets or [],
    }


def match(mid, day, venue="V", innings=None):
    return {
        "match_id": mid,
        "info": {
            "match_type": "T20", "gender": "male", "dates": [day],
            "teams": ["A", "B"], "overs": 20, "balls_per_over": 6,
            "venue": venue, "players": {"A": ["Alice", "Aaron"], "B": ["Bob", "Bill"]},
            "registry": {"people": {"Alice": "a1", "Aaron": "a2", "Bob": "b1", "Bill": "b2"}},
        },
        "innings": innings or [{"team": "A", "overs": [
            *([{"over": 0, "deliveries": [
                delivery(runs=4), delivery(runs=0), delivery(extras={"wides": 1}),
                delivery(runs=1), *([delivery(runs=0)] * 3),
            ]}] if innings is None else []),
            *[{"over": over, "deliveries": [delivery(bowler="Bill" if over % 2 else "Bob", runs=0)] * 6} for over in range(1, 6)],
            {"over": 6, "deliveries": [delivery(runs=1)]},
        ]}],
    }


def test_training_rows_capture_state_before_each_delivery_and_compound_targets():
    rows = extract_training_rows([match("m1", "2025-01-01")], format_name="T20")
    assert len(rows) == 38
    first, second, wide, *_, middle = rows
    assert first["state"]["striker"] == "a1"
    assert first["state"]["non_striker"] == "a2"
    assert first["state"]["bowler"] == "b1"
    assert first["state"]["batter_balls_faced"] == 0
    assert second["state"]["batter_balls_faced"] == 1
    assert second["state"]["runs"] == 4
    assert second["state"]["partnership_runs"] == 4
    assert second["state"]["bowler_workload"] == 1
    assert wide["state"]["runs"] == 4
    assert wide["target"]["extras_by_type"] == {"wides": 1}
    assert wide["target"]["legal"] is False
    assert wide["target"]["outcome_vector"]["wide"] == 1
    assert middle["state"]["match_phase"] == "MIDDLE"
    assert middle["state"]["over"] == 6
    assert middle["state"]["ball"] == 1
    assert middle["state"]["batter_balls_faced"] == 36
    assert middle["state"]["bowler_workload"] == 18


def test_chronology_excludes_same_day_from_player_representations():
    history = [match("m1", "2025-01-01"), match("m2", "2025-01-02", innings=[{"team": "A", "overs": [{"over": 0, "deliveries": [delivery(runs=6)]}]}])]
    rows = extract_training_rows(history, format_name="T20")
    first_history = rows[0]["state"]["pre_match_history"]
    assert first_history["population_prior"]["source"] == "FORMAT_POPULATION_PRIOR_NO_PLAYER_OBSERVATIONS"
    assert "a1" not in first_history["players"]
    later = rows[-1]["state"]["pre_match_history"]["players"]["a1"]
    assert later["coverage"]["matches"] == 1
    assert later["ability"]["balls_faced"] == 37


def test_trained_joint_distribution_retains_compound_mass_and_backoff():
    training = [match("m1", "2025-01-01"), match("m2", "2025-01-02")]
    rows = extract_training_rows(training, format_name="T20")
    model = JointDeliveryModel.fit(rows, format_name="T20", as_of="2025-01-03", archive_sha256="a" * 64)
    state = rows[-1]["state"]
    distribution = model.predict(state)
    assert distribution["status"] == "TRAINED_JOINT_DISTRIBUTION"
    assert math.isclose(sum(distribution["probabilities"].values()), 1.0)
    wide = next(key for key, event in distribution["events"].items() if event["extras_by_type"] == {"wides": 1})
    assert distribution["probabilities"][wide] > 0
    # Unknown match state backs off without discarding the joint event vocabulary.
    unknown = {**state, "venue": "New Ground", "striker": "unseen-batter", "bowler": "unseen-bowler",
               "match_phase": "DEATH", "wickets": 8}
    backed = model.predict(unknown)
    assert backed["conditioning_level"] < distribution["conditioning_level"]
    assert math.isclose(sum(backed["probabilities"].values()), 1.0)


def test_heldout_log_loss_and_brier_compare_same_joint_outcomes():
    rows = extract_training_rows([match("m1", "2025-01-01")], format_name="T20")
    model = JointDeliveryModel.fit(rows, format_name="T20", as_of="2025-01-02", archive_sha256="a" * 64)
    prediction = model.predict(rows[0]["state"])
    actual = rows[0]["target"]
    assert model.log_loss(actual, prediction) == pytest.approx(-math.log(prediction["probabilities"][actual["event_id"]]))
    assert joint_brier(actual, prediction) >= 0
    report = model.evaluate(rows)
    assert report["observations"] == len(rows)
    assert report["log_loss"] >= 0
    assert report["baseline_log_loss"] >= 0
    assert report["brier"] >= 0


def test_fit_rejects_future_observation_and_bad_archive():
    rows = extract_training_rows([match("m1", "2025-01-01")], format_name="T20")
    with pytest.raises(ValueError, match="cutoff"):
        JointDeliveryModel.fit(rows, format_name="T20", as_of="2025-01-01", archive_sha256="a" * 64)
    with pytest.raises(ValueError, match="SHA"):
        JointDeliveryModel.fit(rows, format_name="T20", as_of="2025-01-02", archive_sha256="bad")
