import copy
import pytest

from gl_engine.intelligence.bbl_replacement_replay import observed_rosters


def fixture():
    teams={s:[f"{s}{i}" for i in range(12)] for s in ("A","B")}
    registry={p:f"{i:08x}" for i,p in enumerate(teams["A"]+teams["B"],1)}
    first={"batter":"A0","non_striker":"A1","bowler":"B0"}
    second={"batter":"B11","non_striker":"B1","bowler":"A11",
            "replacements":{"match":[
                {"reason":"impact_player","team":s,"in":f"{s}11","out":f"{s}0"}
                for s in ("A","B")]}}
    return {"info":{"event":{"name":"Big Bash League"},"match_type":"T20","gender":"male",
                    "players":teams,"registry":{"people":registry},"outcome":{"winner":"A"}},
            "innings":[{"team":"A","overs":[{"over":0,"deliveries":[first]}]},
                       {"team":"B","overs":[{"over":0,"deliveries":[second]}]}]}


def test_innings_break_membership_reconstruction():
    d=fixture()
    r=observed_rosters(d)
    ids=d["info"]["registry"]["people"]
    assert r["participant_count"]==24 and r["replacement_count"]==2
    assert r["teams"]["A"]["designated_batter"]==ids["A0"]
    assert r["teams"]["A"]["designated_fielder"]==ids["A11"]
    assert r["teams"]["B"]["designated_batter"]==ids["B11"]
    assert r["teams"]["B"]["designated_fielder"]==ids["B0"]
    for t in r["teams"].values():
        assert len(t["batting_members"])==len(t["fielding_members"])==11
    assert not r["prematch_availability_verified"] and not r["prediction_executed"]


@pytest.mark.parametrize("mutation,reason",[
    ("missing","Twelve participants"),
    ("late","innings-break"),
    ("contradiction","contradicts"),
    ("duplicate","ambiguous"),
    ("fielding","outside reconstructed"),
])
def test_rejects_unsupported_or_inconsistent_rosters(mutation,reason):
    d=copy.deepcopy(fixture())
    over=d["innings"][1]["overs"][0]
    b=over["deliveries"][0]
    if mutation=="missing":b["replacements"]["match"].pop()
    elif mutation=="late":over["over"]=1
    elif mutation=="contradiction":b["batter"]="B0"
    elif mutation=="duplicate":b["replacements"]["match"].append(b["replacements"]["match"][0])
    elif mutation=="fielding":b["wickets"]=[{"player_out":"B11","fielders":[{"name":"A0"}]}]
    with pytest.raises(ValueError,match=reason):
        observed_rosters(d)
