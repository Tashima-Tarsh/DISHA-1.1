from gl_engine.providers.espn import _end_time, _status_text


def test_reject_inverted_times_and_provider_templates():
    start = "2026-12-13T09:00:00Z"
    assert _end_time(start, "2026-12-13T00:00:00Z") is None
    assert _end_time(start, "2026-12-13T10:00:00+02:00") is None
    assert _end_time(start, start) == start
    assert _status_text("{{team}} won") is None
    assert _status_text("Lunch") == "Lunch"
