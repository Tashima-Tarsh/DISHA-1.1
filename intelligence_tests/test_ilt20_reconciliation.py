import pytest
from gl_engine.intelligence.ilt20_reconciliation import legal_balls
from gl_engine.intelligence.ilt20_register_candidates import crosswalk

@pytest.mark.parametrize("overs,expected",[("19.1",115),("20",120),("17.5",107),("0.0",0)])
def test_cricket_overs(overs,expected):
    assert legal_balls(overs)==expected

@pytest.mark.parametrize("overs",["19.6","1.25","-1",""])
def test_invalid_overs(overs):
    with pytest.raises(ValueError):
        legal_balls(overs)

def test_exact_candidate_does_not_verify_identity():
    seed={"teams":[{"code":"T","announced_players":["Alpha","Shared Name","Unknown"]}]}
    people="identifier,name,unique_name\na,Alpha,Alpha\nb,Shared Name,Shared Name B\nc,Shared Name,Shared Name C\n"
    names="identifier,name\na,Alpha\n"
    result=crosswalk(seed,people,names)
    assert result["counts"]=={"UNIQUE_REGISTER_NAME_CANDIDATE":1,"AMBIGUOUS":1,"UNRESOLVED":1}
    assert result["rows"][1]["canonical_candidate_id"] is None
    assert all(not r["independent_identity_verified"] and not r["playing_xi_verified"] for r in result["rows"])
