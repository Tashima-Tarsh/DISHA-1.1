from gl_engine.providers.sportscore import SportScoreAdapter


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"date": "2026-12-16", "matches": [{
            "home": "A", "away": "B", "home_score": "-", "away_score": "120/4",
            "status": "finished", "time": "2026-12-16T00:00:00+00:00",
            "competition": "League", "url": "/cricket/match/a-vs-b/"}]}


class Session:
    def get(self, url, **kwargs):
        assert url.endswith("/api/v1/fixtures/")
        assert kwargs["params"]["sport"] == "cricket"
        return Response()


def test_fixture_normalization_preserves_missing_evidence():
    result = SportScoreAdapter(session=Session()).fixtures(day="2026-12-16")
    assert result["status"] == "WORKING_VERIFIED"
    assert result["count"] == 1
    record = result["records"][0]
    assert record["provider_fixture_id"] == "a-vs-b"
    assert record["home_score"] is None and record["away_score"] == "120/4"
    assert record["playing_xi"] is None and record["toss"] is None
    assert "Powered by SportScore" in result["attribution"]


def test_bad_date_and_limit_fail_before_request():
    adapter = SportScoreAdapter(session=Session())
    for kwargs in ({"day": "bad"}, {"limit": 0}, {"limit": 201}, {"status": "invalid"}):
        try:
            adapter.fixtures(**kwargs)
            assert False, kwargs
        except ValueError:
            pass
