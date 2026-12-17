"""Extend the BBL full-match retrospective without re-running completed fixtures.
Previously exposed historical fold; never counts towards independent confirmation.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import zipfile
import numpy as np
from scripts.run_chronological_full_match_pilot import Priors, doc, run_match, digest

def main():
    p=argparse.ArgumentParser()
    for x in ("archive","folds","prior-report","output"):p.add_argument("--"+x,required=True)
    p.add_argument("--simulations",type=int,default=64,choices=(64,128,256))
    a=p.parse_args()
    fold=json.loads(Path(a.folds).read_bytes())["folds"][-1]
    old=json.loads(Path(a.prior_report).read_bytes())
    done={r["match_id"] for r in old["rows"]}
    if old["cutoff"]!=fold["cutoff"] or old["simulations_per_variant_per_match"]!=a.simulations:
        raise ValueError("Cannot combine different protocols")
    if old["archive_sha256"]!=digest(a.archive) or old["fold_report_sha256"]!=digest(a.folds):
        raise ValueError("Prior protocol provenance mismatch")
    if not done <= set(fold["test_ids"]) or set(fold["training_ids"]) & set(fold["test_ids"]):
        raise ValueError("Invalid fold membership")
    rows=[];excluded=[]
    with zipfile.ZipFile(a.archive) as z:
        prior=Priors(z,fold,"T20")
        for mid in sorted(set(fold["test_ids"])-done,key=lambda mid:(min(doc(z,mid)["info"]["dates"]),mid)):
            try:rows.append(run_match(doc(z,mid),mid,prior,fold,a.simulations,42))
            except (ValueError,KeyError,RuntimeError) as exc:excluded.append({"match_id":mid,"reason":str(exc)})
    all_rows=old["rows"]+rows
    keys=("fantasy_mae","coverage","mean_xi_points","joint_xi_points","relaxed_oracle_points","team_total_mae","wicket_mae","mean_player_mcse")
    metrics={v:{k:float(np.mean([r["metrics"][v][k] for r in all_rows])) for k in keys} for v in ("baseline","candidate")}
    rng=np.random.default_rng(42)
    def ci(a):
        a=np.asarray(a,float);return {"mean":float(a.mean()),"ci95":np.quantile(a[rng.integers(0,len(a),(2000,len(a)))].mean(1),[.025,.975]).tolist()}
    paired={k:ci([r["metrics"]["candidate"][k]-r["metrics"]["baseline"][k] for r in all_rows]) for k in keys}
    result={"status":"RETROSPECTIVE_NOT_INDEPENDENT_NOT_PROMOTED","cutoff":fold["cutoff"],"archive_sha256":digest(a.archive),
            "fold_report_sha256":digest(a.folds),"prior_report_sha256":digest(a.prior_report),"training_matches":len(fold["training_ids"]),
            "fold_matches":len(fold["test_ids"]),"reused_matches":len(done),"new_matches":len(rows),"total_evaluated":len(all_rows),
            "new_trajectories":2*a.simulations*len(rows),"simulations_per_variant_per_match":a.simulations,
            "exclusion_counts":dict(Counter(x["reason"] for x in excluded)),"excluded":excluded,
            "metrics":metrics,"paired_candidate_minus_baseline":paired,
            "scoring_scope":old["scoring_scope"],"contest_constraints_verified":False,
            "independent_confirmation":False,"promotion":False,"rows":all_rows}
    with Path(a.output).open("x") as f:json.dump(result,f,indent=2,allow_nan=False)
    print(json.dumps({k:v for k,v in result.items() if k not in ("rows","excluded")}))
if __name__=="__main__":main()
