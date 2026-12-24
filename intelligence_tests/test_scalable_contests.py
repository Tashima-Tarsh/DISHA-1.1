"""Large-field memory and objective regressions using small deterministic inputs."""
import numpy as np
import pytest

from gl_engine.intelligence.generated_contest import GeneratedField, config, evaluate


def test_contest_config_supports_one_crore_with_validation():
    assert config({"spots": 10_000_000, "seed": 42}) == (10_000_000, 42)
    with pytest.raises(ValueError, match="spots"):
        config({"spots": 10_000_001, "seed": 42})


def test_streaming_field_rank_matches_reference_without_dense_matrix():
    rosters = np.array([list(range(11)), list(range(11)), list(range(11, 22))], dtype=np.int16)
    field = GeneratedField(rosters, np.array([0, 0, 11]), np.array([1, 1, 12]), 22)
    samples = np.arange(2 * 22, dtype=float).reshape(2, 22)
    ours = field.sorted_scores(samples)
    expected = np.array([sum(samples[i, list(range(11))]) + samples[i, 0] + .5 * samples[i, 1]
                         for i in range(2)], dtype=float)
    other = np.array([sum(samples[i, list(range(11, 22))]) + samples[i, 11] + .5 * samples[i, 12]
                      for i in range(2)], dtype=float)
    np.testing.assert_array_equal(ours[:, 0], expected)
    np.testing.assert_array_equal(ours[:, 1], expected)
    np.testing.assert_array_equal(ours[:, 2], other)
    tied = evaluate(ours, ours[:, -1].copy())
    assert tied["sole_first"] == 0
    assert tied["tied_first"] == 2
    assert tied["expected_rank"] == 1
    assert evaluate(ours, ours[:, -1] + 1)["sole_first"] == 2


def test_large_field_rank_streaming_matches_dense_reference():
    rosters = np.tile(np.arange(11, dtype=np.int16), (5000, 1))
    field = GeneratedField(rosters, np.zeros(5000, dtype=np.int16), np.ones(5000, dtype=np.int16), 11)
    samples = np.ones((4, 11))
    dense = evaluate(field.sorted_scores(samples), np.full(4, 12.5))
    streamed = field.evaluate_scores(samples, np.full(4, 12.5), scenario_chunk=1, field_chunk=128)
    assert streamed["sole_first"] == dense["sole_first"] == 0
    assert streamed["tied_first"] == dense["tied_first"] == 4
    assert streamed["top_003_percent"] == dense["top_003_percent"] == 4
    assert streamed["evaluation_memory"] == "BOUNDED_SCENARIO_AND_FIELD_CHUNKS"


def test_sorted_scores_uses_bounded_chunk_shape_and_reproducible_order():
    rosters = np.tile(np.arange(11, dtype=np.int16), (5000, 1))
    field = GeneratedField(rosters, np.zeros(5000, dtype=np.int16), np.ones(5000, dtype=np.int16), 11)
    samples = np.ones((7, 11))
    result = field.sorted_scores(samples, scenario_chunk=2, field_chunk=257)
    assert result.shape == (7, 5000)
    assert np.all(result[:, 0] == 12.5)
    np.testing.assert_array_equal(result, field.sorted_scores(samples, scenario_chunk=3, field_chunk=1000))
