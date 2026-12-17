import pytest
import numpy as np
from gl_engine.intelligence.bbl_matchday import decode_context,ContextModel,DynamicSpell

def test_checksum():
    with pytest.raises(ValueError,match="checksum"):decode_context(b"invalid")
def test_surge_is_four_initial_and_forced_last_legal_start():
    c={"actual":[],"generic":[],"venue":[],"pair":[],"surge_risk":{}}
    m=ContextModel(None,c,"test",np.random.default_rng(4))
    assert m.phase(0,0)=="POWERPLAY" and m.phase(4,0)=="MIDDLE"
    assert m.phase(18,0)=="POWERPLAY" and m.start==18
    assert m.phase(19,0)=="POWERPLAY"
def test_cold_start_spell_is_legal():
    p=DynamicSpell({"spell_players":{}})
    ids=[str(i) for i in range(6)];used={};last=None;history={};rng=np.random.default_rng(1)
    for over in range(20):
        x=p.choose(ids,used,last,over,3,history,rng)
        assert x!=last and used.get(x,0)<4
        used[x]=used.get(x,0)+1;history[x]=over;last=x
    assert sum(used.values())==20 and max(used.values())<=4


def test_matchday_does_not_report_undefined_correlation_as_zero(monkeypatch):
    from gl_engine.intelligence import bbl_matchday as mod
    ids=[str(i) for i in range(22)]
    players={p:{"name":p,"side":"A" if i<11 else "B","role":"BAT"} for i,p in enumerate(ids)}
    fixture={"match_id":"test","match_date":"2026-12-18","source":"test only","teams":{
        s:{"designated_batter":None,"designated_fielder":None} for s in ("A","B")},
        "appearance_ids":[],"batting_first":"A","scoring_source":"test"}
    monkeypatch.setattr(mod,"validate",lambda request,context:(fixture,ids,players,None,None,"ground",[]))
    context={"as_of":"2026-12-17","match_ids":[],"venue_matches":{"ground":0},"role_scoring_matches":0,"power_surge_windows":[]}
    x=np.tile(np.arange(4,dtype=float)[:,None],(1,22))
    x[:,1]=-x[:,0]
    x[:,2]=3
    batch={"player_ids":ids,"audited_innings":8,"seed":42,"samples":x,
           "totals":np.zeros((4,2,2)),"early":np.zeros((4,2)),
           "opp_sum":np.zeros((22,5)),"surges":{},"wins":{}}
    report,_=mod.summarize({"cutoff":"2026-12-17"},context,{"simulations":4},[batch])
    matrix=report["correlation"]
    assert matrix[0][0]==pytest.approx(1)
    assert matrix[0][1]==pytest.approx(-1)
    assert matrix[0][2] is None
    assert matrix[2][0] is None
    assert matrix[2][2] is None
    import json
    json.dumps(report,allow_nan=False)
