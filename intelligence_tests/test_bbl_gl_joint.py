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


@pytest.mark.parametrize("fmt,competition",[("T20","IPL"),("T20","ILT20"),("IT20","International"),("ODI","ODI")])
@pytest.mark.parametrize("credit_rule",[{"exact_credit_targets":[88]},{"min_credits":87.5,"max_credits":88.5}])
def test_universal_matchday_uses_same_joint_engine(fmt,competition,credit_rule):
    from gl_engine.intelligence.bbl_gl_joint import optimize_matchday
    ids=[str(i) for i in range(22)]
    roles=("WK","BAT","AR","BOWL")
    pool=[dict(id=pid,name=pid,side="A" if i<11 else "B",role=roles[i%4],
               credits=8,ownership=25.,captain_ownership=6.,vice_ownership=4.,
               eligible=i in (*range(6),*range(11,16)),source="synthetic test fixture")
          for i,pid in enumerate(ids)]
    # Only one eligible low-ownership captain under the explicit threshold.
    pool[1]["captain_ownership"]=2.
    rules=dict(source="synthetic rule",credit_budget=100,max_per_side=6,
               role_limits={r:[1,5] for r in roles},captain_multiplier=2,
               vice_multiplier=1.5,max_captain_ownership=3,**credit_rule)
    x=np.random.default_rng(123).normal(35,12,(48,22))
    report=dict(research_only=True,format=fmt,competition=competition,
                n_sims=48,audited_innings=96,player_ids=ids,
                players=[{k:p[k] for k in ("id","side","role","name")} for p in pool])
    r=optimize_matchday(report,x,dict(pool=pool,rules=rules))
    assert r["credits"]==88 and r["captain"]=="1"
    assert r["vice_captain"]!="1" and r["constraints_verified"]
    assert r["credit_policy"]=="EXPLICIT" and r["competition"]==competition
    assert r["rank_probability"] is None and not r["guaranteed_unique"]
    assert len(r["player_score_profiles"])==22
    assert sum(p["top_score_share"] for p in r["player_score_profiles"])==pytest.approx(1.)
    pool[0]["captain_ownership"]=None
    with pytest.raises(ValueError,match="ownership"):
        optimize_matchday(report,x,dict(pool=pool,rules=rules))
    diagnostic=optimize_matchday(report,x,dict(pool=pool,rules=rules),allow_missing_ownership=True)
    assert diagnostic["status"]=="OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY"
    with pytest.raises(ValueError,match="ownership policy"):
        optimize_matchday(report,x,dict(pool=pool,rules=rules),allow_missing_ownership="yes")
    pool[0]["captain_ownership"]=6.
    pool[0]["side"]="B"
    with pytest.raises(ValueError,match="contradicts"):
        optimize_matchday(report,x,dict(pool=pool,rules=rules))
    pool[0]["side"]="A"
    with pytest.raises(ValueError,match="ledger-audited"):
        optimize_matchday({**report,"audited_innings":0},x,dict(pool=pool,rules=rules))
    with pytest.raises(ValueError,match="multipliers"):
        optimize_matchday(report,x,dict(pool=pool,rules={**rules,"captain_multiplier":3}))


def test_explicit_five_allrounders_and_ownership_audit():
    from gl_engine.intelligence.bbl_matchday import contest_credit_policy
    ids=[str(i) for i in range(22)]
    roles=["WK","BAT","AR","AR","AR","BOWL","AR","AR","BOWL","BOWL","BOWL"]
    pool=[dict(id=pid,name=pid,side="A" if i<6 or i>=17 else "B",role=roles[i%11],credits=8.,
               ownership=30.,captain_ownership=5.,vice_ownership=3.,eligible=i<11,source="synthetic") for i,pid in enumerate(ids)]
    rules=dict(source="synthetic explicit contest rules",credit_budget=100,max_per_side=7,
               role_limits={"WK":[1,4],"BAT":[1,6],"AR":[1,5],"BOWL":[1,6]},captain_multiplier=2,vice_multiplier=1.5)
    x=np.random.default_rng(1).normal(40,10,(48,22))
    assert contest_credit_policy(rules)=="EXPLICIT"
    result=optimize_joint(x,ids,pool,rules,credit_policy=contest_credit_policy(rules),shortlist=4)
    assert result["constraints_verified"] and result["credits"]==88
    assert sum(p["role"]=="AR" for p in result["players"])==5
    assert result["ownership_mass_audit"]["status"]=="INCOMPLETE_OR_INCONSISTENT_MARGINALS"
    assert result["rank_probability"] is None
    assert contest_credit_policy({"exact_credit_targets":[83.5]})=="BBL_LEGACY"
    rules["role_limits"]["AR"]=[1,4]
    with pytest.raises(ValueError):
        optimize_joint(x,ids,pool,rules,credit_policy="EXPLICIT",shortlist=4)


def test_ownership_does_not_create_fantasy_points():
    x,ids,pool,rules=fixture()
    # Restrict to the only legal target XI, with side/role constraints.
    for i,p in enumerate(pool):
        p["eligible"]=i in (*range(6),*range(11,16))
    rules["exact_credit_targets"]=[83.0]
    rules["captain_multiplier"]=2
    rules["vice_multiplier"]=1.5
    # 11 x 7.5 plus 0.5 for first player.
    result=optimize_joint(x,ids,pool,rules,shortlist=4,credit_policy="EXPLICIT")
    assert result["ownership_bonus"]==0.0
    w=np.zeros(len(ids))
    for p in result["players"]:
        w[ids.index(p["id"])]=2 if p["captain"] else 1.5 if p["vice_captain"] else 1
    k=len(x)//3
    assert result["selection_objective"]==pytest.approx(float(np.quantile(x[k:2*k]@w,.95)))
