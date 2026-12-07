"""Prediction-error accounting for immutable pre-result forecasts.
No promotion or model retraining from unverified contest scores.
"""
import numpy as np
from datetime import datetime

def timestamp(x):
    v=datetime.fromisoformat(x.replace('Z','+00:00'))
    if v.tzinfo is None:raise ValueError('Timezone-aware timestamps required')
    return v

def score_forecast(*,forecast_id,forecast_at,result_at,player_ids,samples,actual,score_version,result_score_version,match_id,result_match_id,source):
    if not forecast_id or not source or match_id!=result_match_id or score_version!=result_score_version:
        raise ValueError('Match identity, scoring version and source must agree')
    if timestamp(forecast_at)>=timestamp(result_at):raise ValueError('Prediction must precede result')
    if len(set(player_ids))!=len(player_ids) or set(actual)!=set(player_ids):raise ValueError('Exact player alignment required')
    x=np.asarray(samples,float);y=np.array([actual[k] for k in player_ids],float)
    if x.ndim!=2 or x.shape[1]!=len(y) or len(x)<2 or not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError('Invalid observations')
    # empirical CRPS = E|X-y| - 0.5 E|X-X'|, calculated in O(n log n).
    sorted_x=np.sort(x,axis=0);n=len(x)
    spread=((2*np.arange(1,n+1)-n-1)[:,None]*sorted_x).sum(axis=0)/(n*n)
    crps=np.abs(x-y).mean(axis=0)-spread
    pred=x.mean(axis=0);err=y-pred;lo,hi=np.quantile(x,[.1,.9],axis=0)
    return {'forecast_id':forecast_id,'match_id':match_id,'score_version':score_version,'result_source':source,'source_independently_verified':False,'n_players':len(y),'n_draws':n,'mae':float(np.abs(err).mean()),'rmse':float(np.sqrt((err**2).mean())),'mean_bias_actual_minus_prediction':float(err.mean()),'crps':float(crps.mean()),'p10_p90_coverage':float(((y>=lo)&(y<=hi)).mean()),'players':[{'id':k,'actual':float(y[i]),'predicted':float(pred[i]),'residual':float(err[i]),'crps':float(crps[i]),'p10':float(lo[i]),'p90':float(hi[i])} for i,k in enumerate(player_ids)],'promotion_eligible':False}

def aggregate(reports):
    if not reports:raise ValueError('At least one evaluated forecast required')
    keys=[(r['forecast_id'],r['match_id']) for r in reports]
    if len(set(keys))!=len(keys):raise ValueError('Duplicate forecast evaluation')
    versions={r['score_version'] for r in reports}
    if len(versions)!=1:raise ValueError('Do not mix scoring versions')
    n=sum(r['n_players'] for r in reports)
    return {'matches':len({r['match_id'] for r in reports}),'forecasts':len(reports),'player_observations':n,'mae':sum(r['mae']*r['n_players'] for r in reports)/n,'rmse':float(np.sqrt(sum(r['rmse']**2*r['n_players'] for r in reports)/n)),'crps':sum(r['crps']*r['n_players'] for r in reports)/n,'bias':sum(r['mean_bias_actual_minus_prediction']*r['n_players'] for r in reports)/n,'coverage':sum(r['p10_p90_coverage']*r['n_players'] for r in reports)/n,'promotion_eligible':False,'reason':'Independent result provenance and chronological candidate evaluation required'}
