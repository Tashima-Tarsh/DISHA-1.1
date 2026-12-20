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

def multivariate_proper_scores(samples, observed, *, order=0.5):
    """Empirical energy and equally weighted mean variogram scores.

    Implements the standard ensemble scores as a separate, bounded diagnostic.
    Inputs must be aligned player-score vectors from one match. Lower is better
    across like-for-like evidence, not a calibrated probability or rank claim.
    Variogram reference: https://repository.library.noaa.gov/view/noaa/22327
    """
    x = np.asarray(samples, dtype=float)
    y = np.asarray(observed, dtype=float)
    if (x.ndim != 2 or y.ndim != 1 or x.shape[1] != len(y)
            or not 2 <= len(x) <= 4096 or not 2 <= len(y) <= 24
            or not np.isfinite(x).all() or not np.isfinite(y).all()):
        raise ValueError("Require 2-4096 finite aligned draws and 2-24 observations")
    if isinstance(order, bool) or not np.isfinite(order) or not 0 < order <= 2:
        raise ValueError("Variogram order must be in (0,2]")
    # Compute the V-statistic exactly for the submitted finite ensemble,
    # using blocks instead of materializing all pairwise vector differences.
    from scipy.spatial.distance import cdist
    n = len(x)
    pair_sum = sum(float(cdist(x[i:i+128], x).sum()) for i in range(0, n, 128))
    energy = float(np.linalg.norm(x-y, axis=1).mean() - pair_sum/(2*n*n))
    i, j = np.triu_indices(len(y), k=1)
    differences = np.abs(y[i]-y[j])**order - (np.abs(x[:,i]-x[:,j])**order).mean(axis=0)
    variogram = float(np.mean(differences**2))
    if not np.isfinite(energy) or not np.isfinite(variogram):
        raise ValueError("Nonfinite joint scoring result")
    return {"status": "JOINT_FORECAST_DIAGNOSTIC_NOT_CERTIFIED",
            "draws": n, "players": len(y), "energy_score": energy,
            "mean_variogram_score": variogram, "variogram_order": float(order),
            "predictive_validation": False}
