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
