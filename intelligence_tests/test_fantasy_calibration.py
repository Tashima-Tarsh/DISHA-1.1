from gl_engine.intelligence.fantasy_calibration import evaluate, fit, predict


def rows():
    return [
        {"match_id": "m1", "match_date": "2025-01-01", "player_points": {"known": 50, "old": 10}},
        {"match_id": "m2", "match_date": "2025-06-01", "player_points": {"known": 70, "new": 20}},
        {"match_id": "m3", "match_date": "2026-01-01", "player_points": {"known": 90, "unseen": 30}},
    ]


def test_chronological_calibration_handles_cold_start_and_future_exclusion():
    data = rows()
    artifact = fit(data[:2], calibration_end="2026-01-01")
    assert artifact["parameters"]["calibration_matches"] == 2
    predictions = predict(artifact, data[:2], before="2026-01-01")
    assert predictions[("m2", "new")] > 0
    result = evaluate(data, artifact, test_start="2026-01-01")
    assert result["test_player_rows"] == 2
    assert result["reconstructed_not_official_platform_ground_truth"] is True
