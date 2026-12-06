"""Offline regression tests only; no fabricated production responses."""
from gl_engine.providers.roanuz_match_api import RoanuzCricketClient
from gl_engine.providers.roanuz_fantasy_api import RoanuzFantasyClient

def test_roanuz_match_unavailable_never_fabricates(monkeypatch):
    monkeypatch.delenv("ROANUZ_API_KEY",raising=False)
    client=RoanuzCricketClient()
    assert client.get_matches()==[]
    assert client.get_match_intelligence("test") == {"status":"UNAVAILABLE","data":None}
    assert client.get_ball_by_ball("test") == {"status":"UNAVAILABLE","data":None}

def test_roanuz_fantasy_unavailable_never_fabricates(monkeypatch):
    monkeypatch.delenv("ROANUZ_API_KEY",raising=False)
    client=RoanuzFantasyClient()
    assert client.get_fantasy_match_points("test") == {"status":"UNAVAILABLE","data":None}
    assert client.get_fantasy_match_credits("test") == {"status":"UNAVAILABLE","data":None}
