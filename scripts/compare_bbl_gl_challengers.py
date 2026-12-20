"""Compare fixed historical BBL GL challengers without same-day result leakage.

Development-only scorecard reconstruction; source roster known retrospectively.
A chronological validation window chooses a single challenger. Later test
window compares only the locked choice against fixed historical baselines.
Not a contest rank, independently qualified model, or production release.
"""
import argparse
from collections import defaultdict
from itertools import groupby
import csv
import hashlib
import json
import math
from pathlib import Path
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, ExtraTreesRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from scripts.benchmark_bbl_historical_gl import lineup, evaluate_lineup, moments

STAT=("runs","balls","fours","sixes","wickets","legal_balls","conceded","dots","maidens","bowled_lbw","catches","stumpings","run_outs_indirect")
CANDIDATES=("prior_mean","prior_recent_upside","ridge_mean","extra_trees_mean","hist_gradient_mean","hist_gradient_q75")


def read_source(player_path,index_path,rank_path):
    index={r["match_id"]:r for r in json.loads(index_path.read_text())}
    by_match=defaultdict(list)
    with player_path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["score_status"]=="SCORED_RELAXED_SOURCE_XI" and row["non_bowler_proxy_points"]:
                row["actual"]=float(row["non_bowler_proxy_points"])
                row["stats"]=[float(row[k]) for k in STAT]
                by_match[row["match_id"]].append(row)
    oracle={}
    with rank_path.open(newline="") as f:
        for r in csv.DictReader(f):
            if r["position"] in ("1","100"):
                oracle.setdefault(r["match_id"],{})[r["position"]]=float(r["points"])
    if set(oracle)!=set(by_match):
        raise ValueError("Leaderboard scorecard match IDs do not agree")
    return index,by_match,oracle


def make_features(index, matches):
    """Never read actual points/statistics or toss for current-day features."""
    hist=defaultdict(list)
    opponent=defaultdict(list)
    venuehist=defaultdict(list)
    g=[0,0.0,0.0]
    rows=[]
    order=sorted(matches,key=lambda mid:(index[mid]["date"],mid))
    for date, group in groupby(order,key=lambda mid:index[mid]["date"]):
        mids=list(group)
        for mid in mids:
            m=index[mid]
            if len(matches[mid])!=22 or len({r["player_id"] for r in matches[mid]})!=22:
                raise ValueError("Not a 22-player unique source roster")
            if not g[0]:continue
            venue=m.get("venue") or ""
            teams=m["teams"]
            for r in matches[mid]:
                pid=r["player_id"];other=next(t for t in teams if t!=r["team"])
                past=hist[pid];points=[x[0] for x in past]
                old_mean,old_sd=moments(points,g)
                m10,s10=moments(points,g,10)
                m3,s3=moments(points,g,3)
                oppmean,_=moments(opponent[pid,other],g)
                venuemean,_=moments(venuehist[pid,venue],g)
                old=np.asarray([x[1] for x in past],dtype=float)
                stats_old=(old.mean(0) if len(old) else np.zeros(len(STAT)))
                stats_recent=(old[-10:].mean(0) if len(old) else np.zeros(len(STAT)))
                # Date and source roster are conditioning inputs; no match outcome fields.
                days_since=999 if not past else (np.datetime64(date)-np.datetime64(past[-1][2])).astype(int)
                features=[len(points),old_mean,old_sd,m10,s10,m3,s3,
                    max(points[-10:]) if points else g[1]/g[0],
                    points[-1] if points else g[1]/g[0],
                    oppmean,len(opponent[pid,other]),venuemean,len(venuehist[pid,venue]),
                    float(days_since),int(date[:4])-2011,int(date[5:7]),
                    *stats_old,*stats_recent]
                rows.append({"match_id":mid,"date":date,"pid":pid,"actual":r["actual"],"x":features,
                             "prior_mean":old_mean,"prior_recent_upside":m10+.5*s10})
        # Delay updating all player/team/venue records until after this date.
        for mid in mids:
            venue=index[mid].get("venue") or ""
            teams=index[mid]["teams"]
            for r in matches[mid]:
                pid=r["player_id"];other=next(t for t in teams if t!=r["team"]);x=r["actual"]
                hist[pid].append((x,r["stats"],date))
                opponent[pid,other].append(x);venuehist[pid,venue].append(x)
                g[0]+=1;g[1]+=x;g[2]+=x*x
    return rows


def model(name):
    if name=="ridge_mean":
        return make_pipeline(StandardScaler(),Ridge(alpha=30.0))
    if name=="extra_trees_mean":
        return ExtraTreesRegressor(n_estimators=80,min_samples_leaf=20,max_features=.8,n_jobs=2,random_state=42)
    if name=="hist_gradient_mean":
        return HistGradientBoostingRegressor(max_iter=100,max_leaf_nodes=15,min_samples_leaf=60,learning_rate=.05,l2_regularization=2,random_state=42,early_stopping=False)
    if name=="hist_gradient_q75":
        return HistGradientBoostingRegressor(loss="quantile",quantile=.75,max_iter=100,max_leaf_nodes=15,min_samples_leaf=60,learning_rate=.05,l2_regularization=2,random_state=42,early_stopping=False)
    raise ValueError("Unknown model")


def evaluate(name,train,test,oracle):
    x=np.asarray([r["x"] for r in test],dtype=float)
    if name.startswith("prior_"):
        predicted=np.array([r[name] for r in test])
    else:
        fitted=model(name).fit(np.asarray([r["x"] for r in train],dtype=float),np.array([r["actual"] for r in train]))
        predicted=fitted.predict(x)
    groups=defaultdict(dict); actuals=defaultdict(dict); dates={}
    for r,p in zip(test,predicted):
        groups[r["match_id"]][r["pid"]]=float(p)
        actuals[r["match_id"]][r["pid"]]=r["actual"]
        dates[r["match_id"]]=r["date"]
    results=[]
    for mid,prior in groups.items():
        players,c,v=lineup(prior);actual=actuals[mid]
        pts=evaluate_lineup(players,c,v,actual)
        upper=oracle[mid]["1"];cutoff=oracle[mid]["100"]
        if pts>upper+1e-8:
            raise ValueError("XI exceeds verified oracle")
        results.append({"method":name,"match_id":mid,"date":dates[mid],
            "player_ids":"|".join(sorted(players)),"captain_id":c,"vice_id":v,
            "actual_points":pts,"oracle_points":upper,"gap":upper-pts,
            "position100_points":cutoff,"meets_position100_score":pts>=cutoff})
    out={"matches":len(results),"mean_points":float(np.mean([r["actual_points"] for r in results])),
         "mean_oracle_gap":float(np.mean([r["gap"] for r in results])),
         "median_points":float(np.median([r["actual_points"] for r in results])),
         "meets_position100_score":sum(r["meets_position100_score"] for r in results)}
    if name!="prior_recent_upside" and name!="hist_gradient_q75":
        out["player_point_mae"]=float(np.mean(np.abs(predicted-np.array([r["actual"] for r in test]))))
    return out,results


def paired_date_bootstrap(records, selected, baselines=("prior_mean", "prior_recent_upside"), draws=5000):
    outcomes=defaultdict(dict)
    date={}
    for r in records:
        if r["partition"]=="test":
            outcomes[r["match_id"]][r["method"]]=r["actual_points"]
            date[r["match_id"]]=r["date"]
    output={}
    for base in baselines:
        groups=defaultdict(list)
        for mid in sorted(outcomes):
            groups[date[mid]].append(outcomes[mid][selected]-outcomes[mid][base])
        blocks=list(groups.values())
        sums=np.asarray([sum(g) for g in blocks])
        sizes=np.asarray([len(g) for g in blocks])
        rng=np.random.default_rng(20261220)
        sample=rng.integers(0,len(blocks),size=(draws,len(blocks)))
        stats=sums[sample].sum(axis=1)/sizes[sample].sum(axis=1)
        vals=np.asarray([v for g in blocks for v in g])
        output[base]={"paired_mean_delta":float(vals.mean()),"date_blocks":len(blocks),
            "bootstrap_ci95":[float(x) for x in np.quantile(stats,[.025,.975])],
            "fraction_strictly_better":float((vals>0).mean()),"bootstrap_draws":draws}
    return output


def compare(rows,oracle):
    dates=sorted({r["date"] for r in rows})
    # Locked 60/20/20 whole-date boundaries; no same-day leakage.
    d1,d2=dates[int(.6*len(dates))],dates[int(.8*len(dates))]
    train=[r for r in rows if r["date"]<d1]
    val=[r for r in rows if d1<=r["date"]<d2]
    test=[r for r in rows if r["date"]>=d2]
    if not min(len(train),len(val),len(test)):raise ValueError("Empty partition")
    validation={};records=[]
    for name in CANDIDATES:
        validation[name],rs=evaluate(name,train,val,oracle)
        records.extend(dict(r,partition="validation") for r in rs)
    # Selection criterion fixed before final-window evaluation. Baselines compete.
    best=max(CANDIDATES,key=lambda k:(validation[k]["mean_points"],-CANDIDATES.index(k)))
    names=list(dict.fromkeys([best,"prior_mean","prior_recent_upside"]))
    final={}
    for name in names:
        final[name],rs=evaluate(name,train+val,test,oracle)
        records.extend(dict(r,partition="test") for r in rs)
    return {"schema":"disha.bbl.gl-challenger-comparison.v1",
        "scope":"PREVIOUSLY_EXPOSED_DEVELOPMENT_ONLY_SOURCE_XI_CONDITIONAL",
        "selection_metric":"mean actual reconstructed XI points on chronological validation",
        "selected":best,"validation_metrics":validation,"final_test_metrics":final,
        "paired_test_uncertainty":paired_date_bootstrap(records,best),
        "split":{"train_dates":[dates[0],train[-1]["date"]],"validation_dates":[d1,val[-1]["date"]],
                 "test_dates":[d2,dates[-1]],"train_matches":len({r["match_id"] for r in train}),
                 "validation_matches":len({r["match_id"] for r in val}),"test_matches":len({r["match_id"] for r in test})},
        "qualification_count_increment":0,"frozen_candidate_changed":False},records


def main():
    p=argparse.ArgumentParser()
    p.add_argument("player_scores",type=Path);p.add_argument("index",type=Path);p.add_argument("rankings",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args();idx,matches,oracle=read_source(a.player_scores,a.index,a.rankings)
    rows=make_features(idx,matches); summary,records=compare(rows,oracle)
    summary["input_sha256"]={path.name:hashlib.sha256(path.read_bytes()).hexdigest() for path in (a.player_scores,a.index,a.rankings)}
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"comparison.json").write_text(json.dumps(summary,indent=2))
    with (a.output/"lineups.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(records[0]));w.writeheader();w.writerows(records)
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()
