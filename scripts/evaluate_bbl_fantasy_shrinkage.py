"""Chronological player-points shrinkage using existing BBL joint simulations.

All historical points are reconstructed with the same all-BAT scoring scope
as retained samples; no platform-role or credit claims. The blend weight is
fixed before evaluation, not tuned on this exposed development cohort.
"""
import argparse
from collections import defaultdict
from datetime import date
import json
from pathlib import Path
import zipfile
import numpy as np
from gl_engine.historical_replay import replay_match
from gl_engine.complete_events import empty_player, scorecard_fantasy
from scripts.run_chronological_full_match_pilot import digest, doc
from scripts.audit_bbl_joint_backtest import xi_weights


def prior_points(z,fold):
    cutoff=date.fromisoformat(fold["cutoff"])
    players=defaultdict(list); population=[]; excluded=0; used=[]
    for mid in fold["training_ids"]:
        d=doc(z,mid);i=d["info"]
        if max(max(i["dates"]),d["meta"]["created"])>=fold["cutoff"]:
            raise ValueError("Training evidence not before cutoff")
        if i.get("outcome",{}).get("method") or i.get("outcome",{}).get("result"):
            excluded+=1;continue
        ids=[i["registry"]["people"][name] for names in i["players"].values() for name in names]
        if len(ids)!=22 or len(set(ids))!=22:
            excluded+=1;continue
        try:
            r=replay_match(d)
            if r["unsupported_events"] or set(r["players"])-set(ids) or len(r["innings"])!=2:
                excluded+=1;continue
            card={pid:r["players"].get(pid,empty_player()) for pid in ids}
            pts=scorecard_fantasy(card,participation=dict.fromkeys(ids,True),roles=dict.fromkeys(ids,"BAT"))["player_points"]
        except (ValueError,KeyError,TypeError):
            excluded+=1;continue
        age=(cutoff-date.fromisoformat(max(i["dates"]))).days
        weight=2**(-age/730.)
        for pid,value in pts.items():
            players[pid].append((value,weight));population.append((value,weight))
        used.append(mid)
    if not population:raise ValueError("No prior points")
    return players,population,used,excluded


def weighted_quantile(values,weights,q):
    x=np.asarray(values,float);w=np.asarray(weights,float)
    if x.ndim!=1 or x.shape!=w.shape or not len(x) or not np.isfinite(x).all() or not np.isfinite(w).all() or (w<0).any() or w.sum()<=0:
        raise ValueError("Invalid weighted empirical distribution")
    ix=np.argsort(x,kind="stable"); x=x[ix];w=w[ix]
    return float(x[min(np.searchsorted(np.cumsum(w),q*w.sum()),len(x)-1)])


def estimate(samples,ids,players,population):
    """Fixed 50% shrinkage toward pre-cutoff recency-weighted player history.
    Prior itself shrinks to population by five effective appearances.
    Median is the MAE estimator; mean is the expected-point XI objective.
    """
    x=np.asarray(samples,float)
    if x.ndim!=2 or x.shape[1]!=len(ids) or len(ids)!=22 or len(set(ids))!=22 or not np.isfinite(x).all():
        raise ValueError("Invalid joint samples")
    pv,pw=np.asarray(population,float).T
    pm=float(np.average(pv,weights=pw));pd=weighted_quantile(pv,pw,.5)
    means=[];medians=[]
    for j,pid in enumerate(ids):
        rows=players.get(pid,[])
        if rows:
            v,w=np.asarray(rows,float).T
            eff=w.sum()
            mu=(float(v@w)+5*pm)/(eff+5)
            med=weighted_quantile(np.append(v,pd),np.append(w,5.),.5)
        else:mu,med=pm,pd
        means.append(.5*x[:,j].mean()+.5*mu)
        medians.append(.5*np.median(x[:,j])+.5*med)
    return np.array(means),np.array(medians)


def evaluate(report,players,population):
    rows=[]
    for r in report["rows"]:
        c=r["metrics"]["candidate"]; b=r["metrics"]["baseline"]
        ids=c["player_ids"];x=np.asarray(c["joint_samples"],float);y=np.asarray(c["observed_points"],float)
        if ids!=b["player_ids"] or not np.array_equal(y,b["observed_points"]):
            raise ValueError("Misaligned historical comparison")
        mu,median=estimate(x,ids,players,population)
        baseline_mean=np.asarray(b["joint_samples"],float).mean(0)
        raw=x.mean(0); raw_med=np.median(x,axis=0)
        selected=xi_weights(mu)
        rows.append({"match_id":r["match_id"],"date":r["date"],
            "baseline_mae":float(np.mean(abs(baseline_mean-y))),
            "candidate_mean_mae":float(np.mean(abs(raw-y))),
            "candidate_median_mae":float(np.mean(abs(raw_med-y))),
            "blend_mean_mae":float(np.mean(abs(mu-y))),
            "blend_median_mae":float(np.mean(abs(median-y))),
            "baseline_xi":float(y@xi_weights(baseline_mean)),
            "candidate_xi":float(y@xi_weights(raw)),
            "blend_xi":float(y@selected),"oracle":float(y@xi_weights(y)),
            "player_ids":ids,"blended_mean":mu.tolist(),"blended_median":median.tolist(),
            "observed_points":y.tolist(),"selected_ids":[p for p,w in zip(ids,selected) if w>0],
            "captain":ids[int(np.argmax(selected))],"vice_captain":ids[int(np.flatnonzero(selected==1.5)[0])]})
    rng=np.random.default_rng(42)
    def paired(a,b):
        x=np.array([r[a]-r[b] for r in rows]);return {"difference":float(x.mean()),"ci95":np.quantile(x[rng.integers(0,len(x),(2000,len(x)))].mean(1),[.025,.975]).tolist()}
    keys=("baseline_mae","candidate_mean_mae","candidate_median_mae","blend_mean_mae","blend_median_mae","baseline_xi","candidate_xi","blend_xi","oracle")
    return {"metrics":{k:float(np.mean([r[k] for r in rows])) for k in keys},
        "paired_blend_median_vs_baseline":paired("blend_median_mae","baseline_mae"),
        "paired_blend_median_vs_candidate_median":paired("blend_median_mae","candidate_median_mae"),
        "paired_blend_xi_vs_candidate":paired("blend_xi","candidate_xi"),"rows":rows}


def main():
    p=argparse.ArgumentParser()
    for k in ("archive","folds","report","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();fold=json.loads(Path(a.folds).read_bytes())["folds"][-1];report=json.loads(Path(a.report).read_bytes())
    if report["archive_sha256"]!=digest(a.archive) or report["fold_report_sha256"]!=digest(a.folds):
        raise ValueError("Source provenance mismatch")
    if set(fold["training_ids"]) & {r["match_id"] for r in report["rows"]}:
        raise ValueError("Train/test overlap")
    with zipfile.ZipFile(a.archive) as z:players,population,used,excluded=prior_points(z,fold)
    result=evaluate(report,players,population)
    result.update({"status":"DEVELOPMENT_ONLY_NOT_INDEPENDENT","cutoff":fold["cutoff"],"prior_matches":len(used),"prior_excluded":excluded,"prior_players":len(players),"evaluation_matches":len(report["rows"]),"new_trajectories":0,"blend":.5,"half_life_days":730,"population_pseudo_appearances":5,"scoring_scope":"ALL_BAT_RECONSTRUCTION_NOT_PLATFORM_TRUTH","constraints_verified":False,"promotion":False,"archive_sha256":digest(a.archive),"fold_report_sha256":digest(a.folds),"source_report_sha256":digest(a.report)})
    with Path(a.output).open("x") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!="rows"}))
if __name__=="__main__":main()
