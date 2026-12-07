import numpy as np
import pytest
from gl_engine.intelligence.gl_tail import feasible_rosters,threshold_scores
def test_strict_constraints():
    pool=[{'id':str(i),'side':'A' if i<11 else 'B','role':('WK','BAT','AR','BOWL')[i%4],'credits':9} for i in range(22)]
    r={'credit_budget':100,'max_per_side':7,'role_limits':{k:[1,5] for k in ('WK','BAT','AR','BOWL')},'captain_multiplier':2,'vice_multiplier':1.5,'source':'TEST_ONLY'}
    x=feasible_rosters(pool,r)
    assert x.shape[1]==11 and ((x<11).sum(1)<=7).all() and ((x>=11).sum(1)<=7).all()
    assert all((np.bincount(row%4,minlength=4)>=1).all() for row in x[:100])
    with pytest.raises(ValueError):feasible_rosters(pool,{**r,'credit_budget':98})
def test_field_threshold():
    samples=np.arange(22,dtype=float)[None,:]
    picks=np.tile(np.arange(11),(10000,1))
    result=threshold_scores(samples,(picks,np.full(10000,10),np.full(10000,9)),{'captain_multiplier':2,'vice_multiplier':1.5})
    assert result.tolist()==[69.5]
