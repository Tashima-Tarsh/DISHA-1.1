from gl_engine.providers.sportmonks import SportmonksAdapter


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"data": {"id": 3, "localteam_id": 40, "visitorteam_id": 41,
                         "type": "T20I", "status": "Finished", "note": "Result",
                         "starting_at": "2018-10-12T16:00:00.000000Z",
                         "localteam": {"name": "A"}, "visitorteam": {"name": "B"},
                         "tosswon": {"name": "B"}, "elected": "batting",
                         "lineup": []}}


class Session:
    def get(self, url, **kwargs):
        assert url.endswith("/fixtures/3")
        assert kwargs["params"]["api_token"] == "token"
        assert "lineup" in kwargs["params"]["include"]
        return Response()


def test_missing_token_is_explicit_authorization_required(monkeypatch):
    monkeypatch.delenv("SPORTMONKS_API_TOKEN", raising=False)
    result = SportmonksAdapter().fixture(3)
    assert result["status"] == "AUTHORIZATION_REQUIRED"
    assert result["records"] == []


def test_authorized_fixture_preserves_missing_lineup(monkeypatch):
    monkeypatch.setenv("SPORTMONKS_API_TOKEN", "token")
    result = SportmonksAdapter(session=Session()).fixture(3)
    assert result["status"] == "WORKING_VERIFIED"
    record = result["record"]
    assert record["toss"]["winner"] == "B"
    assert record["playing_xi"] is None
    assert record["playing_xi_verified"] is False


def test_include_budget_and_identifier_are_validated():
    adapter = SportmonksAdapter()
    for fixture_id, includes in ((0, ("lineup",)), (3, ()), (3, tuple("12345678901"))):
        try:
            adapter.fixture(fixture_id, includes)
            assert False
        except ValueError:
            pass
