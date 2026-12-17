import pytest
from gl_engine.intelligence.starting_xi import reconstruct_starting_xi

def fixture():
    a=[f"a{i}" for i in range(12)];b=[f"b{i}" for i in range(11)]
    return {"info":{"teams":["A","B"],"players":{"A":a,"B":b},
            "registry":{"people":{p:p for p in a+b}}},
            "innings":[{"overs":[{"over":0,"deliveries":[{"replacements":{"match":[
            {"team":"A","in":"a11","out":"a0","reason":"impact_player"}]}}]}]}]}

def test_recover_initial_xi_and_replacement():
    d=fixture();r=reconstruct_starting_xi(d)
    assert set(r["starting_xi"]["A"])=={f"a{i}" for i in range(11)}
    assert "a11" in r["final_active_xi"]["A"] and "a0" not in r["final_active_xi"]["A"]
    assert len(r["source_participants"]["A"])==12
    assert r["replacements"][0]["reason"]=="impact_player"

def test_missing_replacement_fails_closed():
    d=fixture();d["innings"]=[]
    with pytest.raises(ValueError):reconstruct_starting_xi(d)

def test_wrong_team_replacement_fails_closed():
    d=fixture();d["innings"][0]["overs"][0]["deliveries"][0]["replacements"]["match"][0]["team"]="B"
    with pytest.raises(ValueError):reconstruct_starting_xi(d)
