"""Read-only diagnostics on retained BBL full-match samples; no new trajectories."""
import argparse, hashlib, json
from pathlib import Path
import numpy as np

def run(doc):
    if doc.get("schema_version")!="disha.bbl.full-match-validation.v1":
        raise ValueError("Unexpected retained report schema")
    rows=doc["analyses"]
    if not rows or len({r["match_id"] for r in rows})!=len(rows):
        raise ValueError("Missing or duplicate match evidence")
    points=[]; totals=[]; wickets=[]; energies=[]; half=[]; mcse=[]; coverage=[]
    for r in rows:
        ids=r["player_ids"]
        s=np.asarray(r["samples"],dtype=float)
        if len(ids)!=22 or len(set(ids))!=22 or s.ndim!=2 or s.shape!=(doc["trajectories_per_match"],22) or s.shape[0]<4 or not np.isfinite(s).all():
            raise ValueError("Invalid retained joint matrix")
        if set(ids)!=set(r["actual_fantasy"]):
            raise ValueError("Missing aligned reconstructed fantasy points")
        y=np.asarray([r["actual_fantasy"][i] for i in ids],float)
        if not np.isfinite(y).all():raise ValueError("Invalid observed points")
        points.extend((s.mean(axis=0)-y).tolist())
        lo,hi=np.quantile(s,[.1,.9],axis=0)
        coverage.extend(((y>=lo)&(y<=hi)).tolist())
        pair=np.linalg.norm(s[:,None,:]-s[None,:,:],axis=2)
        n=len(s)
        energies.append(float(np.linalg.norm(s-y,axis=1).mean()-pair.sum()/(2*n*(n-1))))
        half.extend(np.abs(s[:n//2].mean(axis=0)-s[n//2:].mean(axis=0)).tolist())
        mcse.extend((s.std(axis=0,ddof=1)/np.sqrt(n)).tolist())
        for side in ("A","B"):
            for key,actual,acc in (("team_totals","actual_totals",totals),("wickets","actual_wickets",wickets)):
                x=np.asarray(r[key][side],float)
                if x.shape!=(n,) or not np.isfinite(x).all() or (x<0).any() or (key=="wickets" and (x>10).any()):
                    raise ValueError("Invalid retained innings samples")
                acc.append(float(x.mean()-r[actual][side]))
    def summary(x):
        a=np.asarray(x)
        return {"n":len(a),"bias":float(a.mean()),"mae":float(np.abs(a).mean()),"rmse":float(np.sqrt(np.square(a).mean()))}
    return {"schema_version":"disha.bbl.retained-full-match-diagnostic.v1","scope":"PREVIOUSLY_EXPOSED_RECONSTRUCTED_DEVELOPMENT_ONLY",
            "matches":len(rows),"trajectories_per_match":doc["trajectories_per_match"],
            "fantasy":summary(points),"team_totals":summary(totals),"wickets":summary(wickets),
            "fantasy_p10_p90_coverage":float(np.mean(coverage)),
            "joint_energy_score":float(np.mean(energies)),
            "mean_player_mcse":float(np.mean(mcse)),
            "median_player_split_half_abs_difference":float(np.median(half)),
            "p90_player_split_half_abs_difference":float(np.quantile(half,.9)),
            "legal_ball_ledger":"NOT_RETAINED","partnerships":"NOT_RETAINED",
            "bowling_allocations":"NOT_RETAINED","separate_seed_reproduction":"NOT_EXECUTED",
            "official_platform_ground_truth":False,"matched_baseline_comparison":"NOT_EXECUTED",
            "scientific_qualification":False,"new_simulations":0}
def main():
    p=argparse.ArgumentParser();p.add_argument("input");p.add_argument("output");a=p.parse_args()
    raw=Path(a.input).read_bytes();report=run(json.loads(raw));report["input_sha256"]=hashlib.sha256(raw).hexdigest()
    with Path(a.output).open("x") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(json.dumps(report))
if __name__=="__main__":main()
