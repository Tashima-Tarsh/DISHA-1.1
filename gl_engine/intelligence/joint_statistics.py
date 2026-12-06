"""Joint statistics calculated only from aligned observations or simulated draws.

No assumed player-pair coefficients. Zero variance has undefined correlation.
Intervals from repeated simulated draws would measure Monte Carlo error, not
model calibration; do not present them as predictive confidence intervals.
"""
from itertools import combinations
import numpy as np

def joint_pair_report(player_ids, samples, *, thresholds=None):
    ids=list(player_ids)
    x=np.asarray(samples,dtype=float)
    if len(ids)!=22 or len(set(ids))!=22 or any(not isinstance(p,str) or not p for p in ids):
        raise ValueError("22 distinct player identities required")
    if x.ndim!=2 or x.shape[1]!=22 or len(x)<2 or not np.isfinite(x).all():
        raise ValueError("At least two finite aligned 22-player draws required")
    if thresholds is not None:
        if not isinstance(thresholds,dict) or set(thresholds)!=set(ids):
            raise ValueError("Explicit threshold for every player required")
        if any(type(v) not in (float,int) or not np.isfinite(v) for v in thresholds.values()):
            raise ValueError("Finite numeric thresholds required")
        hits=x>=np.array([thresholds[p] for p in ids])
    else:
        hits=None
    cov=np.cov(x,rowvar=False,ddof=1)
    std=np.sqrt(np.diag(cov))
    pairs=[]
    for a,b in combinations(range(22),2):
        r={"player_a":ids[a],"player_b":ids[b],"draws":len(x),
           "covariance":float(cov[a,b]),"correlation":float(np.clip(cov[a,b]/(std[a]*std[b]),-1,1)) if std[a]>0 and std[b]>0 else None}
        if hits is not None:
            both=int(np.count_nonzero(hits[:,a]&hits[:,b]))
            na=int(np.count_nonzero(hits[:,a]));nb=int(np.count_nonzero(hits[:,b]))
            r.update(both_exceed_count=both,both_exceed_probability=both/len(x),
                     b_exceeds_given_a=both/na if na else None,a_exceeds_given_b=both/nb if nb else None,
                     a_exceed_count=na,b_exceed_count=nb)
        pairs.append(r)
    return {"status":"DESCRIPTIVE_ALIGNED_SCENARIO_STATISTICS_NOT_CALIBRATED_FORECAST",
            "pair_count":len(pairs),"draws":len(x),"pairs":pairs,
            "covariance":cov.tolist(),"covariance_method":"sample_covariance_no_fixed_shrinkage",
            "thresholds":thresholds,"model_uncertainty_calibrated":False,
            "historical_pair_validation_complete":False}
