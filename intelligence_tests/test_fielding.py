import pytest

from gl_engine.intelligence.fielding import FieldingRequest, attribute_fielding


def request(kind="caught"):
    return FieldingRequest(kind, "batter", "bowler", ("f1", "f2", "wk"), "wk", "POWERPLAY")


def test_fielding_team_and_wicketkeeper_validation():
    assert attribute_fielding(request(), lambda req: "f1") == "f1"
    with pytest.raises(ValueError, match="fielding XI"):
        attribute_fielding(request(), lambda req: "opposition")
    assert attribute_fielding(request("stumped"), lambda req: "wk") == "wk"
    with pytest.raises(ValueError, match="wicketkeeper"):
        attribute_fielding(request("stumped"), lambda req: "f1")
    assert attribute_fielding(request("run out"), lambda req: {"f1": "direct", "f2": "indirect"}) == {"f1": "direct", "f2": "indirect"}
    with pytest.raises(ValueError, match="directness"):
        attribute_fielding(request("run out"), lambda req: {"f1": "unknown"})
