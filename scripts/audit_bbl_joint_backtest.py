"""Retained BBL joint-sample retrospective diagnostic, not contest rank validation.

Uses a relaxed XI upper bound (no unverifiable credits/roles). All selections are
made from the retained predicted samples before comparing reconstructed outcomes.
Chronological interval adjustment uses only earlier match dates.
"""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile
import numpy as np


def xi_weights(values):
    values = np.asarray(values,float)
    if values.shape != (22,) or not np.isfinite(values).all():
        raise ValueError("22 finite player values required")
    order = np.argsort(-values,kind="stable")
    weights = np.zeros(22)
    weights[order[:11]] = 1.
    weights[order[0]] = 2.
    weights[order[1]] = 1.5
    return weights


def joint_selection(samples):
    """Propose XI/C/VC from predicted scenarios; select on disjoint sample block."""
    split=len(samples)//2
    proposal, evaluation=samples[:split],samples[split:]
    base=xi_weights(proposal.mean(axis=0))
    unique={tuple(base)}
    unique.update(tuple(xi_weights(s)) for s in proposal)
    candidates=np.asarray(sorted(unique))
    totals=evaluation @ candidates.T
    scores=np.quantile(totals,.8,axis=0)
    # Fixed diagnostic objective, not a contest-field probability.
    i=int(np.argmax(scores))
    return candidates[i]


def run(doc, dates):
    if doc.get("schema_version")!="disha.bbl.full-match-validation.v1":
        raise ValueError("Unexpected retained evidence")
    rows=sorted(doc["analyses"],key=lambda r:(dates[r["match_id"]],r["match_id"]))
    if len({r["match_id"] for r in rows})!=len(rows):
        raise ValueError("Duplicate match ID")
    split=dates[rows[len(rows)//2]["match_id"]]
    calibration=[]; heldout=[]; selections=[]
    for r in rows:
        ids=r["player_ids"];x=np.asarray(r["samples"],float)
        if len(set(ids))!=22 or x.shape!=(doc["trajectories_per_match"],22) or len(x)<4 or not np.isfinite(x).all():
            raise ValueError("Invalid joint score matrix")
        if set(ids)!=set(r["actual_fantasy"]):
            raise ValueError("Unaligned actual points")
        y=np.array([r["actual_fantasy"][p] for p in ids],float)
        if not np.isfinite(y).all():
            raise ValueError("Invalid outcomes")
        mean=xi_weights(x.mean(axis=0));joint=joint_selection(x);oracle=xi_weights(y)
        scores={"mean":float(y@mean),"joint":float(y@joint),"relaxed_oracle":float(y@oracle)}
        assert scores["relaxed_oracle"]+1e-9>=max(scores["mean"],scores["joint"])
        def lineup(w):
            return {"players":[p for p,v in zip(ids,w) if v>0],
                    "captain":ids[int(np.argmax(w))],
                    "vice_captain":ids[int(np.flatnonzero(w==1.5)[0])]}
        selections.append({"match_id":r["match_id"],"date":dates[r["match_id"]],**scores,
                           "mean_selection":lineup(mean),"joint_selection":lineup(joint),
                           "oracle_selection":lineup(oracle)})
        lo,hi=np.quantile(x,[.1,.9],axis=0)
        excess=np.maximum(np.maximum(lo-y,y-hi),0.)
        if dates[r["match_id"]]<split:
            calibration.append(excess)
        else:heldout.append((lo,hi,y))
    if not calibration or not heldout:
        raise ValueError("Insufficient chronological interval partitions")
    # One pooled residual expansion fitted only on the earlier development dates;
    # no formal coverage guarantee for correlated players.
    margin=float(np.quantile(np.concatenate(calibration),.8,method="higher"))
    old=np.concatenate([(y>=lo)&(y<=hi) for lo,hi,y in heldout])
    new=np.concatenate([(y>=lo-margin)&(y<=hi+margin) for lo,hi,y in heldout])
    def avg(key):
        return float(np.mean([r[key] for r in selections]))
    delta=np.array([r["joint"]-r["mean"] for r in selections])
    rng=np.random.default_rng(42)
    ci=np.quantile(delta[rng.integers(0,len(delta),(2000,len(delta)))].mean(axis=1),[.025,.975]).tolist()
    return {"schema_version":"disha.bbl.relaxed-joint-backtest.v1",
            "status":"DEVELOPMENT_ONLY_NOT_CONTEST_RANK_NOT_LEGAL_LINEUP",
            "matches":len(rows),"trajectories_reused_per_match":doc["trajectories_per_match"],
            "new_trajectories":0,"role_credit_constraints_verified":False,
            "observed_points_scope":"PREVIOUSLY_RECONSTRUCTED_ALL_BAT_ROLE_NOT_OFFICIAL",
            "oracle_scope":"UNCONSTRAINED_UPPER_BOUND_11_DISTINCT_PLAYERS_WITH_C_VC",
            "mean_selection_points":avg("mean"),"joint_selection_points":avg("joint"),
            "mean_relaxed_oracle_points":avg("relaxed_oracle"),
            "mean_selection_oracle_gap":avg("relaxed_oracle")-avg("mean"),
            "joint_selection_oracle_gap":avg("relaxed_oracle")-avg("joint"),
            "joint_minus_mean_paired_ci95":ci,
            "calibration":{"cutoff":split,"fit_matches":len(calibration),"test_matches":len(heldout),
                "target_nominal":.8,"method":"EARLIER_MATCH_POOLED_RESIDUAL_EXPANSION_DIAGNOSTIC",
                "expansion_points_each_side":margin,"raw_coverage":float(old.mean()),
                "adjusted_coverage":float(new.mean()),
                "raw_mean_width":float(np.mean([np.mean(hi-lo) for lo,hi,y in heldout])),
                "adjusted_mean_width":float(np.mean([np.mean(hi-lo) for lo,hi,y in heldout]))+2*margin},
            "rows":selections,"promotion":False}


def main():
    p=argparse.ArgumentParser()
    for arg in ("report","archive","output"):p.add_argument("--"+arg,required=True)
    a=p.parse_args()
    raw=Path(a.report).read_bytes();doc=json.loads(raw)
    with zipfile.ZipFile(a.archive) as z:
        dates={r["match_id"]:min(json.loads(z.read(r["match_id"]+".json"))["info"]["dates"]) for r in doc["analyses"]}
    result=run(doc,dates)
    result["source_report_sha256"]=hashlib.sha256(raw).hexdigest()
    result["archive_sha256"]=hashlib.sha256(Path(a.archive).read_bytes()).hexdigest()
    with Path(a.output).open("x") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k!="rows"}))
if __name__=="__main__":main()
