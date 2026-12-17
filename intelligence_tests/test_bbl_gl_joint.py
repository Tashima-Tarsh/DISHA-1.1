import numpy as np
import pytest
from gl_engine.intelligence.bbl_gl_joint import optimize_joint

def fixture():
    ids=[str(i) for i in range(23)]
    pool=[{"id":i,"name":i,"side":"A" if j<11 else "B","role":["WK","BAT","AR","BOWL"][j%4],"credits":7.5 if j!=0 else 8,"ownership":30.,"captain_ownership":5.,"vice_ownership":3.,"eligible":j<22,"source":"test"} for j,i in enumerate(ids)]
    rules={"source":"test","credit_budget":100,"exact_credit_targets":[82.5,83.5],"role_limits":{r:[1,6] for r in ("WK","BAT","AR","BOWL")},"max_per_side":7}
    return np.random.default_rng(1).normal(50,15,(48,23)),ids,pool,rules
def test_exact_credit_and_separate_ownership():
    x,ids,pool,rules=fixture()
    # Reduce feasible pool for a fast test, with both team sides represented.
    for j in (5,6,7,8,9,10,16,17,18,19):pool[j]["eligible"]=False
    r=optimize_joint(x,ids,pool,rules,shortlist=4)
    assert r["credits"]==82.5 and r["constraints_verified"] and r["captain"]!=r["vice_captain"]
    assert len(r["players"])==11 and all(p["eligible"] for p in r["players"])
    pool[1]["vice_ownership"]=None
    with pytest.raises(ValueError,match="ownership"):optimize_joint(x,ids,pool,rules)
    assert optimize_joint(x,ids,pool,rules,shortlist=4,allow_missing_ownership=True)["status"]=="OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY"
def test_budget_cannot_be_bypassed():
    x,ids,pool,rules=fixture();rules["credit_budget"]=80
    with pytest.raises(ValueError,match="budget"):optimize_joint(x,ids,pool,rules)
