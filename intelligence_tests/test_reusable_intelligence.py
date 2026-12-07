import numpy as np
import pytest
from gl_engine.intelligence.spell_intelligence import legal_options,SpellPolicy
from gl_engine.intelligence.contingency import summarize
from gl_engine.intelligence.prediction_learning import score_forecast
def test_legal_allocation_feasibility():
    ids=[str(i) for i in range(5)];used={};last=None
    for o in range(50):
        p=legal_options(ids,used,last,o,50)[0]
        assert p!=last
        used[p]=used.get(p,0)+1;last=p
    assert set(used.values())=={10}
def test_script_conditional_impact():
    a={'dismissals':[[1,7,'a','b',1],[2,13,'c','b',5]],'bowling_overs':[[0,'b','a',0]],'wickets':2,'legal_balls':300,'runs':100}
    b={'dismissals':[],'bowling_overs':[],'wickets':0,'legal_balls':30,'runs':101,'target':101}
    r=summarize([[a,b]],np.array([[4.,64.]]),['a','b'],'ODI')
    assert next(x for x in r if x['event']=='FIRST_POWERPLAY_COLLAPSE')['frequency']==1
    assert next(x for x in r if x['event']=='FIRST_EARLY_WICKET_b_VS_a')['conditional_player_mean']['b']==64
def test_learning_crps_and_time_guard():
    kw=dict(forecast_id='f',forecast_at='2025-01-01T00:00:00Z',result_at='2025-01-02T00:00:00Z',player_ids=['a'],samples=[[0],[2]],actual={'a':1},score_version='v',result_score_version='v',match_id='m',result_match_id='m',source='test')
    r=score_forecast(**kw);assert r['mae']==0 and r['crps']==.5 and not r['promotion_eligible']
    with pytest.raises(ValueError):score_forecast(**{**kw,'result_at':kw['forecast_at']})
