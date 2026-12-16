from scripts.scorecard_availability import availability_partition, scorecard_availability


def test_scorecard_availability_excludes_same_day_creation(tmp_path):
    for match_id, day, created in (("old", "2024-01-01", "2023-12-31"),
                                    ("same", "2025-01-02", "2025-01-02"),
                                    ("later", "2026-01-02", "2026-01-03")):
        (tmp_path / (match_id + ".json")).write_text(__import__("json").dumps({
            "meta": {"created": created}, "info": {"dates": [day]}}))
    result = scorecard_availability(sorted(tmp_path.glob("*.json")))
    assert result["counts"]["CALIBRATION:True"] == 1
    assert result["counts"]["DEVELOPMENT:False"] == 1
    assert result["counts"]["CONFIRMATION:False"] == 1
    assert all(not row["available_prematch"] for row in result["matches"] if row["match_id"] != "old")


def test_partition_boundaries_are_chronological():
    assert availability_partition("2024-12-31") == "CALIBRATION"
    assert availability_partition("2025-01-01") == "DEVELOPMENT"
    assert availability_partition("2026-01-01") == "CONFIRMATION"
