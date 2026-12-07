"""Format isolation and ODI innings rules; real archive training is a separate AWS build."""
import numpy as np
import pytest
from gl_engine.intelligence.delivery import _eligible,format_phase,OUTCOMES
from gl_engine.ball_simulator import BallByBallGenerativeSimulator

def test_format_isolation():
    info={'match_type':'ODI','gender':'male','overs':50,'balls_per_over':6}
    assert _eligible(info,'male','ODI')
    assert not _eligible(info,'male','T20')
    assert not _eligible(info,'female','ODI')
    assert [format_phase(o,'ODI') for o in [0,9,10,39,40,49]]==['POWERPLAY','POWERPLAY','MIDDLE','MIDDLE','DEATH','DEATH']
    with pytest.raises(ValueError):BallByBallGenerativeSimulator(match_format='ODI')

def test_odi_innings_full_allocation():
    p=np.zeros(len(OUTCOMES));p[0]=1
    sim=BallByBallGenerativeSimulator(delivery_model=lambda **kw:p,match_format='ODI')
    a=[{'id':str(i)} for i in range(11)]
    b=[{'id':str(i)} for i in range(11,16)]
    schedule=[str(11+i%5) for i in range(50)]
    card=sim.simulate_innings(a,b,bowling_schedule=schedule)
    assert sum(card[x['id']]['balls'] for x in a)==300
    assert all(card[x['id']]['legal_balls']==60 for x in b)
    with pytest.raises(ValueError):sim.simulate_innings(a,b,bowling_schedule=schedule[:20])
