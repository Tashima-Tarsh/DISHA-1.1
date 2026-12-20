"""Matched, historical Dream11 comparison of Ridge and retained simulation.
Never loads a prospective holdout or frozen candidate model. Uses previously
exposed, retained full-match simulation matrices; no new trajectories.
The shift of sample marginals is a diagnostic, not a physical cricket replay.
"""
import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from scripts.compare_bbl_gl_challengers import read_source, make_features, model
from scripts.benchmark_bbl_historical_gl import lineup, evaluate_lineup


def locked_ridge(rows, cutoff, expected):
    # Ridge selected on the earlier challenger validation set and re-fitted
    # once before the 114-match later test window.
    train=[r for r in rows if r["date"]<cutoff]
    test=[r for r in rows if r["date"]>=cutoff]
    fitted=model("ridge_mean").fit(np.array([r["x"] for r in train]),np.array([r["actual"] for r in train]))
    preds=fitted.predict(np.array([r["x"] for r in test]))
    by=defaultdict(dict)
    for r,value in zip(test,preds):by[r["match_id"]][r["pid"]]=float(value)
    if set(by)!=set(expected):raise ValueError("Ridge evaluation cohort mismatch")
    for mid,p in by.items():
        ids,c,v=lineup(p);e=expected[mid]
        if set(ids)!=set(e["player_ids"].split("|")) or c!=e["captain_id"] or v!=e["vice_id"]:
            raise ValueError("Locked Ridge selections failed reproduction")
    return by


def weights(utilities, ids):
    picks,c,v=lineup(dict(zip(ids,utilities)))
    return np.array([2.0 if p==c else 1.5 if p==v else 1.0 if p in picks else 0.0 for p in ids])


def shifted(samples, ridge, alpha):
    if samples.ndim!=2 or samples.shape[1]!=len(ridge) or not np.isfinite(samples).all():
        raise ValueError("Invalid joint samples")
    return samples+alpha*(ridge-samples.mean(axis=0))


def joint_tail(samples, ids, ridge):
    """Fixed 80th-percentile objective on split simulated draws, not a field."""
    if len(samples)<8:raise ValueError("Insufficient retained samples")
    n=len(samples)//2
    proposals,evaluation=samples[:n],samples[n:]
    # Candidate generation on first block, and Ridge lineup fixed independently.
    cand={tuple(weights(row,ids)) for row in proposals}
    cand.add(tuple(weights(proposals.mean(axis=0),ids)))
    cand.add(tuple(weights(ridge,ids)))
    candidates=np.array(sorted(cand))
    q=np.quantile(evaluation @ candidates.T,.8,axis=0)
    return candidates[int(np.argmax(q))]


def variants(doc):
    if doc.get("schema_version")=="disha.bbl.full-match-validation.v1":
        if doc.get("cohort")!="FROZEN_80_MATCH_DEVELOPMENT" or doc.get("promotion") is not False:
            raise ValueError("Retained development evidence required")
        for r in doc["analyses"]:
            yield r["match_id"], {"retained":(r["player_ids"],r["samples"],r["actual_fantasy"])}
    elif doc.get("status")=="RETROSPECTIVE_NOT_INDEPENDENT_NOT_PROMOTED":
        if doc.get("independent_confirmation") is not False or doc.get("promotion") is not False:
            raise ValueError("Development-only retrospective evidence required")
        for r in doc["rows"]:
            out={}
            for name in ("baseline","candidate"):
                v=r["metrics"][name]
                if len(v["observed_points"])!=len(v["player_ids"]):
                    raise ValueError("Incomplete observed-point identity alignment")
                out[name]=(v["player_ids"],v["joint_samples"],dict(zip(v["player_ids"],v["observed_points"])))
            yield r["match_id"],out
    else: raise ValueError("Unrecognized or non-development report")


def matchup_scores(doc,matches,oracle,ridge):
    results=[]; excluded=[];seen=set()
    for mid,engine in variants(doc):
        if mid in seen: raise ValueError("Duplicate simulation fixture")
        seen.add(mid)
        if mid not in matches or mid not in ridge:
            excluded.append({"match_id":mid,"reason":"NOT_IN_LOCKED_RIDGE_TEST"});continue
        actual=matches[mid]["points"]
        if any(len(ids)!=22 or len(set(ids))!=22 or set(ids)!=set(actual) or
               set(obs)!=set(actual) or any(float(obs[p])!=actual[p] for p in actual)
               for ids,_,obs in engine.values()):
            excluded.append({"match_id":mid,"reason":"SCORE_TARGET_OR_IDENTITY_MISMATCH"});continue
        row={"match_id":mid,"date":matches[mid]["date"],"methods":{}}
        allids=sorted(actual)
        r=np.array([ridge[mid][p] for p in allids]);y=np.array([actual[p] for p in allids])
        def record(name,w,mae=None):
            picks=[p for p,x in zip(allids,w) if x]
            if len(picks)!=11 or sum(w==2)!=1 or sum(w==1.5)!=1:
                raise ValueError("Bad fantasy XI weights")
            c=allids[int(np.argmax(w))];v=allids[int(np.flatnonzero(w==1.5)[0])]
            points=evaluate_lineup(picks,c,v,actual)
            upper=oracle[mid]["1"];threshold=oracle[mid]["100"]
            if points>upper+1e-8:raise ValueError("Exceeded exact relaxed oracle")
            data={"points":points,"oracle_gap":upper-points,"meets_position100_score":points>=threshold,
                  "player_ids":picks,"captain_id":c,"vice_id":v}
            if mae is not None:data["player_mae"]=float(mae)
            row["methods"][name]=data
        record("ridge_mean",weights(r,allids),np.abs(r-y).mean())
        for name,(ids,samples,_) in engine.items():
            perm=[ids.index(p) for p in allids]
            x=np.asarray(samples,float)
            if x.ndim!=2 or x.shape[1]!=22 or not np.isfinite(x).all():
                raise ValueError("Invalid simulation matrix")
            expected=doc.get("trajectories_per_match",doc.get("simulations_per_variant_per_match"))
            if len(x)!=expected:raise ValueError("Trajectory count mismatch")
            x=x[:,perm]
            mu=x.mean(axis=0)
            record(name+"_mean",weights(mu,allids),np.abs(mu-y).mean())
            record(name+"_joint",joint_tail(x,allids,r))
            for alpha,label in ((.5,"blend50"),(1.,"ridge_shift")):
                z=shifted(x,r,alpha)
                if not np.allclose(z-z.mean(axis=0),x-x.mean(axis=0)):
                    raise ValueError("Joint residual covariance changed")
                record(name+"_"+label+"_mean",weights(z.mean(axis=0),allids),np.abs(z.mean(axis=0)-y).mean())
                record(name+"_"+label+"_joint",joint_tail(z,allids,r))
        results.append(row)
    return sorted(results,key=lambda r:(r["date"],r["match_id"])),excluded


def metrics(rows,method):
    a=[r["methods"][method] for r in rows]
    result={"matches":len(a),"mean_points":float(np.mean([r["points"] for r in a])),
            "mean_oracle_gap":float(np.mean([r["oracle_gap"] for r in a])),
            "meets_position100_score":sum(r["meets_position100_score"] for r in a)}
    if all("player_mae" in r for r in a): result["player_mae"]=float(np.mean([r["player_mae"] for r in a]))
    return result


def paired(rows,method,control="ridge_mean"):
    groups=defaultdict(list)
    for r in rows:
        groups[r["date"]].append(r["methods"][method]["points"]-r["methods"][control]["points"])
    a=np.array([sum(v) for v in groups.values()]);n=np.array([len(v) for v in groups.values()])
    rng=np.random.default_rng(20261220);sample=rng.integers(0,len(a),size=(5000,len(a)))
    b=a[sample].sum(axis=1)/n[sample].sum(axis=1)
    return {"mean_delta":float(a.sum()/n.sum()),"ci95":[float(x) for x in np.quantile(b,[.025,.975])],"date_blocks":len(a)}


def summarize(rows,excluded):
    if len(rows)<8:raise ValueError("Too little aligned simulation evidence")
    dates=sorted({r["date"] for r in rows})
    cutoff=dates[len(dates)//2]
    cal=[r for r in rows if r["date"]<cutoff];test=[r for r in rows if r["date"]>=cutoff]
    names=sorted(rows[0]["methods"])
    if any(sorted(r["methods"])!=names for r in rows):raise ValueError("Inconsistent methods")
    calibration={m:metrics(cal,m) for m in names}
    best=max(names,key=lambda m:(calibration[m]["mean_points"],m))
    # Every diagnostic method fixed before observing outcomes. Selection uses
    # only the earlier development subset; final leaderboard is diagnostic.
    final={m:metrics(test,m) for m in names}
    return {"matched":len(rows),"excluded":excluded,"cutoff":cutoff,
            "calibration_matches":len(cal),"later_test_matches":len(test),
            "selected_on_calibration":best,"calibration":calibration,"later_test":final,
            "selected_vs_ridge_later_test":paired(test,best),
            "all_matched_diagnostic":{m:metrics(rows,m) for m in names},
            "qualification_count_increment":0}


def main():
    p=argparse.ArgumentParser()
    for name in ("player_scores","index","rankings","ridge_comparison","ridge_lineups","retained_report","newer_report","output"):
        p.add_argument(name,type=Path)
    a=p.parse_args();index,mrows,oracle=read_source(a.player_scores,a.index,a.rankings)
    # read_source uses row list per match
    matches={mid:{"date":index[mid]["date"],"points":{r["player_id"]:r["actual"] for r in rows}}
             for mid,rows in mrows.items()}
    rows=make_features(index,mrows)
    comparison=json.loads(a.ridge_comparison.read_text())
    if comparison["selected"]!="ridge_mean":raise ValueError("Expected locked Ridge challenger")
    with a.ridge_lineups.open(newline="") as f:
        expected={r["match_id"]:r for r in csv.DictReader(f) if r["partition"]=="test" and r["method"]=="ridge_mean"}
    ridge=locked_ridge(rows,comparison["split"]["test_dates"][0],expected)
    reports={}
    details={}
    for name,path in (("retained_25_trajectory",a.retained_report),("newer_64_trajectory",a.newer_report)):
        rows,excluded=matchup_scores(json.loads(path.read_text()),matches,oracle,ridge)
        reports[name]=summarize(rows,excluded);details[name]=rows
    sets=[{r["match_id"] for r in rows} for rows in details.values()]
    summary={"schema":"disha.bbl.ridge-vs-simulation-joint-development.v1",
             "scope":"PREVIOUSLY_EXPOSED_CONDITIONAL_SOURCE_ROSTER_MATCHED_DEVELOPMENT",
             "reports":reports,"unique_aligned_matches":len(sets[0]|sets[1]),"overlap_between_reports":len(sets[0]&sets[1]),
             "ridge_test_cohort":len(ridge),"new_simulation_trajectories":0,
             "selection_scope":"historical reconstructed relaxed XI and ordered C/VC, no verified platform roles/credits/contest ownership",
             "qualification_count_increment":0,"production_promoted":False,
             "input_sha256":{x.name:hashlib.sha256(x.read_bytes()).hexdigest() for x in (a.player_scores,a.index,a.rankings,a.ridge_comparison,a.ridge_lineups,a.retained_report,a.newer_report)}}
    a.output.mkdir(parents=True,exist_ok=False)
    (a.output/"summary.json").write_text(json.dumps(summary,indent=2))
    (a.output/"match_method_results.json").write_text(json.dumps(details,indent=2))
    for name,r in reports.items():
        print(name,"matched",r["matched"],"calibration",r["calibration_matches"],"later-test",r["later_test_matches"],"selected",r["selected_on_calibration"])
        print("CALIBRATION",json.dumps({k:round(v["mean_points"],2) for k,v in r["calibration"].items()}))
        print("LATER TEST",json.dumps({k:round(v["mean_points"],2) for k,v in r["later_test"].items()}))
        print("selected vs ridge",r["selected_vs_ridge_later_test"])
    print("unique",summary["unique_aligned_matches"],"overlap",summary["overlap_between_reports"])


if __name__=="__main__":main()
