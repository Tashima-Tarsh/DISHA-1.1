import pytest
from gl_engine.intelligence.fixture_feed import normalize

def test_no_invented_fixture_metadata():
    raw={"id":"fixture-example","teams":["A","B"]}
    got=normalize("espncricinfo",raw)
    assert got["format"] is None and got["gender"] is None
    assert got["toss"] is None and got["playing_xi"] is None
    assert got["status"]=="UNKNOWN"
    assert got["id"]==normalize("espncricinfo",raw)["id"]
    assert got["id"]!=normalize("cricbuzz",raw)["id"]

def test_reject_missing_teams_and_identity():
    with pytest.raises(ValueError): normalize("cricbuzz",{"teams":["A","B"]})
    with pytest.raises(ValueError): normalize("cricbuzz",{"id":"1","teams":["A","A"]})

def test_source_toss_not_inferred():
    got=normalize("cricbuzz",{"id":"1","teams":["A","B"],"toss":{"winner":"C","decision":"bat"},"playing_xi":{"A":["a"],"B":["b"]}})
    assert got["toss"] is None and got["playing_xi"] is None
