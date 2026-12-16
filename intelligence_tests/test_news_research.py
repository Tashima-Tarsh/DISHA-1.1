import pytest

from gl_engine.providers.news_research import search_wikipedia, unavailable_news_sources


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"query": {"search": [
            {"title": "BBL Team", "pageid": 1, "timestamp": "2024-01-01T00:00:00Z", "snippet": "<span>Team</span> news"},
            {"title": "Future", "pageid": 2, "timestamp": "2025-01-01T00:00:00Z", "snippet": "Future"},
        ]}}


class Session:
    def get(self, url, **kwargs):
        assert kwargs["params"]["srsearch"] == "Big Bash"
        return Response()


def test_wikipedia_is_attributed_unconfirmed_and_cutoff_safe(monkeypatch):
    for key in ("GNEWS_API_KEY", "NEWSDATA_API_KEY", "CURRENTS_API_KEY", "MEDIASTACK_API_KEY", "GUARDIAN_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    result = search_wikipedia("Big Bash", before="2024-06-01T00:00Z", session=Session())
    assert result["count"] == 1
    assert result["records"][0]["confirmation"] == "UNCONFIRMED_BACKGROUND_RESEARCH"
    assert result["records"][0]["playing_xi_verified"] is False
    assert len(unavailable_news_sources()) == 5


def test_news_query_limits_and_cutoff_are_validated():
    for kwargs in ({"query": ""}, {"query": "Big Bash", "limit": 0}, {"query": "Big Bash", "before": "2024-01-01"}):
        with pytest.raises(ValueError):
            search_wikipedia(**kwargs)
