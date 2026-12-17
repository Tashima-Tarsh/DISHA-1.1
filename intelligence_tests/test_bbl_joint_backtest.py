import numpy as np
from scripts.audit_bbl_joint_backtest import xi_weights, joint_selection, run

def test_relaxed_oracle_and_joint_weights():
    y=np.arange(22,dtype=float)
    w=xi_weights(y)
    assert sum(w>0)==11 and max(w)==2 and sum(w==1.5)==1
    assert y@w==sum(y[-11:])+y[-1]+.5*y[-2]
    assert sum(joint_selection(np.tile(y,(25,1)))>0)==11

def test_chronological_coverage_and_gap():
    ids=[str(i) for i in range(22)]
    rows=[{"match_id":str(i),"player_ids":ids,"samples":[list(range(22))]*25,
        "actual_fantasy":{p:float(j+i) for j,p in enumerate(ids)}} for i in range(4)]
    r=run({"schema_version":"disha.bbl.full-match-validation.v1","analyses":rows,"trajectories_per_match":25},
          {str(i):f"2024-01-0{i+1}" for i in range(4)})
    assert r["calibration"]["fit_matches"]==2 and r["calibration"]["test_matches"]==2
    assert r["mean_selection_oracle_gap"]==0
    assert not r["role_credit_constraints_verified"] and not r["promotion"]
