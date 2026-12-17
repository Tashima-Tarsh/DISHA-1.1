import numpy as np
from scripts.evaluate_bbl_fantasy_shrinkage import estimate, weighted_quantile
def test_weighted_quantile_and_cold_start():
    assert weighted_quantile([1,10],[9,1],.5)==1
    ids=[str(i) for i in range(22)]
    x=np.full((64,22),50.)
    mu,med=estimate(x,ids,{},[(30.,1.)])
    assert np.allclose(mu,40) and np.allclose(med,40)
def test_recent_player_prior():
    ids=[str(i) for i in range(22)]
    mu,med=estimate(np.full((64,22),50.),ids,{"0":[(100.,1.)]*10},[(30.,1.)])
    assert mu[0]>mu[1] and med[0]>med[1]
