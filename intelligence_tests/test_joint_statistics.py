import numpy as np
import pytest
from gl_engine.intelligence.joint_statistics import joint_pair_report
from gl_engine.intelligence.actual_result import actual_result_report


def test_joint_pairs_derived_from_aligned_draws():
    ids = [str(i) for i in range(22)]
    x = np.tile(np.arange(4, dtype=float)[:, None], (1, 22))
    x[:, 1] = -x[:, 0]
    x[:, 2] = 3
    thresholds = {player_id: 0 for player_id in ids}
    lower_thresholds = {player_id: 1 for player_id in ids}
    report = joint_pair_report(ids, x, thresholds=thresholds,
                               lower_thresholds=lower_thresholds)
    assert report["pair_count"] == 231
    assert len(report["pairs"]) == 231
    assert report["pairs"][0]["correlation"] == pytest.approx(-1)
    assert report["pairs"][0]["spearman"] == pytest.approx(-1)
    assert report["pairs"][1]["correlation"] is None
    assert report["pairs"][1]["spearman"] is None
    assert report["pairs"][0]["both_exceed_count"] == 1
    assert report["pairs"][0]["b_exceeds_given_a"] == .25
    assert report["pairs"][0]["both_below_count"] == 2
    assert report["pairs"][0]["both_below_probability"] == .5
    assert report["covariance_method"] == "sample_covariance_no_fixed_shrinkage"
    assert not report["historical_pair_validation_complete"]
    with pytest.raises(ValueError):
        joint_pair_report(ids, x, thresholds={"0": 0})
    with pytest.raises(ValueError):
        joint_pair_report(ids, x, lower_thresholds={"0": 0})


def test_spearman_uses_average_ranks_for_ties():
    ids = [str(i) for i in range(22)]
    samples = np.zeros((4, 22))
    samples[:, 0] = [1, 1, 2, 2]
    samples[:, 1] = [1, 2, 2, 3]
    report = joint_pair_report(ids, samples)
    tied_pair = next(pair for pair in report["pairs"]
                     if (pair["player_a"], pair["player_b"]) == ("0", "1"))
    assert tied_pair["spearman"] == pytest.approx(np.sqrt(0.5))


def test_retro_result_only_with_complete_actual_rows():
    args = dict(match_id="test", forecast_cutoff="2026-12-01T12:00:00+00:00",
                result_at="2026-12-01T20:00:00+00:00", result_source="test evidence",
                entry_id="a", expected_participants=3)
    entries = [{"entry_id": "a", "actual_points": 100},
               {"entry_id": "b", "actual_points": 110},
               {"entry_id": "c", "actual_points": 100}]
    report = actual_result_report(**args, entries=entries)
    assert report["rank"] == 2 and report["tied_entries"] == 2
    assert report["source_independently_verified"] is False
    assert actual_result_report(**args, entries=entries[:2])["rank"] is None
    with pytest.raises(ValueError):
        actual_result_report(**args, entries=entries[:2] + entries[:1])
