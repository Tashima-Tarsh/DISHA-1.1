from gl_engine.providers.thesportsdb import TheSportsDBAdapter


class Response:
    status_code = 200
    text = "{}"

    def raise_for_status(self):
        return None

    def json(self):
        return {"countries": [
            {"idLeague": "1", "strLeague": "Cricket League", "strSport": "Cricket",
             "strCountry": "Example", "strGender": "Male", "strCurrentSeason": "2026"},
            {"idLeague": "2", "strLeague": "Football League", "strSport": "Soccer"},
        ]}


class Session:
    def get(self, url, params, timeout):
        assert params == {"s": "Cricket"}
        assert timeout == 5
        return Response()


def test_competition_adapter_returns_only_verified_cricket_metadata(monkeypatch):
    monkeypatch.setenv("THESPORTSDB_API_KEY", "authorized")
    result = TheSportsDBAdapter(session=Session()).cricket_competitions()
    assert result["status"] == "WORKING_VERIFIED"
    assert result["count"] == 1
    assert result["records"][0]["fixtures_supported"] is False
    assert result["records"][0]["playing_xi_supported"] is False


def test_missing_authorization_never_calls_network(monkeypatch):
    monkeypatch.delenv("THESPORTSDB_API_KEY", raising=False)
    monkeypatch.delenv("DISHA_ALLOW_THESPORTSDB_TEST_KEY", raising=False)
    adapter = TheSportsDBAdapter()
    assert adapter.cricket_competitions() == {"status": "AUTHORIZATION_REQUIRED", "records": []}
    assert adapter.get_playing_xi("unknown") is None
