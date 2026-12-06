import numpy as np
import pytest
from gl_engine.intelligence.population_prior import PopulationColdStart,population_prior
from gl_engine.intelligence.delivery import OUTCOMES,WICKET

class Model:
    artifact={"gender":"female"}
    index={"batter=a":0,"bowler=b":1}
    def __call__(self,**kwargs):
        return np.ones(len(OUTCOMES))/len(OUTCOMES)

def test_observed_prior_and_resolved_identity():
    data=population_prior()
    p=PopulationColdStart(Model(),gender="female",resolved_ids={"a","b","c"})
    p.require_coverage(["a","c"],["b"])
    assert p.metadata()["untrained_batters"]==["c"]
    expected=np.array([data["counts"]["female"]["POWERPLAY"][o] for o in OUTCOMES],float)
    expected/=expected.sum()
    assert np.allclose(p(batter_id="c",bowler_id="b",phase="POWERPLAY"),expected)
    assert p(batter_id="c",bowler_id="b",phase="POWERPLAY",free_hit=True)[WICKET]==0
    assert np.allclose(p(batter_id="a",bowler_id="b",phase="POWERPLAY"),np.ones(len(OUTCOMES))/len(OUTCOMES))
    with pytest.raises(ValueError,match="identity"):
        p.require_coverage(["unknown"],["b"])
    assert p.metadata()["individual_skill_estimated"] is False
