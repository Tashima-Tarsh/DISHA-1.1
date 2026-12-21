"""Recompute T20 chronological test metrics from AWS-generated frozen samples.

No training, tuning, platform-rank inference, or mutation of the original
manifest. The XI/CVC score example is an unconstrained diagnostic only.
"""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import numpy as np


def read_rows(path):
    rows = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    ids = [r["match_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate match IDs")
    return rows


def _samples(row, key):
    n = 22 if key == "players" else 2
    x, y = np.asarray(row[key], float), np.asarray(row["actual_"+key], float)
    if x.ndim != 2 or x.shape[1] != n or not len(x) or y.shape != (n,) or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Invalid matched sample arrays")
    return x,y


def _metrics(row, key, parameters):
    x,y = _samples(row,key)
    mu,lo,hi = x.mean(axis=0),np.quantile(x,.1,axis=0),np.quantile(x,.9,axis=0)
    if key=="players":
        offset=np.asarray([parameters["bias_by_role"].get(r,parameters["pooled_bias"]) for r in row["roles"]])
        width=np.asarray([parameters["interval_expansion_by_role"].get(r,parameters["pooled_expansion"]) for r in row["roles"]])
    else:
        offset=np.asarray(parameters["bias_by_innings"])
        width=parameters["interval_expansion"]
    cmu,clo,chi=mu+offset,lo+offset-width,hi+offset+width
    if key in ("team_totals","wickets"):
        upper=10 if key=="wickets" else np.inf
        cmu,clo,chi=(np.clip(a,0,upper) for a in (cmu,clo,chi))
    return {"raw_mae":float(np.abs(mu-y).mean()),"cal_mae":float(np.abs(cmu-y).mean()),
            "raw_coverage":float(((lo<=y)&(y<=hi)).mean()),"cal_coverage":float(((clo<=y)&(y<=chi)).mean()),
            "raw_bias":float((mu-y).mean()),"cal_bias":float((cmu-y).mean()),
            "raw_interval_score":float((hi-lo+10*np.maximum(lo-y,0)+10*np.maximum(y-hi,0)).mean()),
            "cal_interval_score":float((chi-clo+10*np.maximum(clo-y,0)+10*np.maximum(y-chi,0)).mean())}


def aggregate(rows):
    return {k:float(np.mean([row[k] for row in rows])) for k in rows[0]} if rows else {}


def _score_gap(row):
    x,y=_samples(row,"players")
    ids=row["player_ids"]
    if len(ids)!=22 or len(set(ids))!=22:
        raise ValueError("22 distinct player IDs required by frozen sample format")
    # Diagnostic: ignore credit/role/team constraints, which are absent in the source.
    # Select eleven by frozen mean and give top two the multipliers.
    order=sorted(range(len(ids)),key=lambda i:(-x[:,i].mean(),ids[i]))[:11]
    oracle=sorted(range(len(ids)),key=lambda i:(-y[i],ids[i]))[:11]
    base=float(y[oracle].sum()-y[order].sum())
    c=float(y[oracle[0]]-y[order[0]])
    vc=.5*float(y[oracle[1]]-y[order[1]])
    return {"base_gap":base,"captain_gap":c,"vice_gap":vc,"total_gap":base+c+vc,
            "oracle_overlap":len(set(order)&set(oracle))}


def evaluate(rows, source):
    test=[r for r in rows if r["split"]=="test"]
    if not test:
        raise ValueError("No frozen test matches")
    metrics={}
    for key in ("team_totals","wickets","players"):
        params=source[key]["parameters"]
        observed=[_metrics(r,key,params) for r in test]
        summary=aggregate(observed)
        prior=source[key]["test"]["metrics"]
        for k,v in summary.items():
            if not np.isclose(v,prior[k],rtol=1e-9,atol=1e-9):
                raise ValueError("Frozen manifest/sample discrepancy: "+key+" "+k)
        groups=defaultdict(list)
        for r,o in zip(test,observed):
            groups[r["league"]].append(o)
        metrics[key]={"matches":len(test),"metrics":summary,
                      "leagues":{l:{"matches":len(v),**aggregate(v)} for l,v in groups.items()},
                      "per_match":[{"match_id":r["match_id"],"date":r["date"],"league":r["league"],**o} for r,o in zip(test,observed)]}
    gaps=[_score_gap(r) for r in test]
    return {"total_matches":len(rows),"test_matches":len(test),
            "audited_trajectories":sum(r["audited"] for r in rows),
            "recomputed":metrics,"unconstrained_score_gap":aggregate(gaps),
            "score_gap_scope":"Retrospective unconstrained score diagnostic; no credits/official roles/contest field or actual rank.",
            "observed_rank_calibration":"NOT_ESTABLISHED"}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--manifest",required=True,type=Path)
    p.add_argument("--male",required=True,type=Path)
    p.add_argument("--female",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    a=p.parse_args()
    manifest=json.loads(a.manifest.read_text())
    result={"schema":"disha.t20.frozen-sample-diagnostic.v1","scope":"Existing AWS samples, retrospective temporal test; no new training.",
            "source_sha256":{k:hashlib.sha256(getattr(a,k).read_bytes()).hexdigest() for k in ("manifest","male","female")},
            "results":{g:evaluate(read_rows(getattr(a,g)),manifest["results"][g]) for g in ("male","female")}}
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
