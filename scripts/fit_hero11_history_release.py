"""Fit and validate historical ownership priors using archived Hero11 aggregates.

Input is the four checksum-identified JSON extracts. The older 16 contests
select a shrinkage strength by fixture-held-out MAE; Dec 28 and 29 are a
chronological held-out *historical-pool* check. Nothing here asserts a
verified frozen pre-lock capture or uses rank/points in the model.
"""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import numpy as np

from gl_engine.intelligence.hero11_predictions import estimate


NEUTRAL = np.array([50.,100/22,100/22])
FIELDS = ["ownership","captain_ownership","vice_ownership"]


def prior(groups, alpha):
    history = defaultdict(list)
    for players in groups.values():
        for name, values in players.items():
            # Tiny OCR fragments and non-playing selections in old PDFs are not
            # reliable name training targets; retain every observed holdout row.
            if values[0] >= 1:
                history[name].append(values)
    return {name:[len(values), *np.round((np.sum(values,axis=0)+alpha*NEUTRAL)/(len(values)+alpha),5)]
            for name, values in history.items()}


def check(players, history):
    rows = [dict(id=name,name=name,eligible=True,**dict.fromkeys(FIELDS)) for name in players]
    predicted = estimate(rows, history={"players":history})
    actual = np.array(list(players.values()))
    estimates = np.array([[predicted[n][k] for k in FIELDS] for n in players])
    uniform = np.array([1100.,100.,100.])/len(players)
    return np.mean(abs(estimates-actual),axis=0),np.mean(abs(uniform-actual),axis=0)


def fit(sources):
    older = {m["match"]:{p["name"].strip().casefold():[p["sel_pct"],p["c_pct"],p["vc_pct"]] for p in m["players"]}
             for m in sources[0]["data"]}
    b = sources[1]["data"]
    hold = {b["match"]:{name.strip().casefold():[100*x/b["entries"] for x in vals]
                        for name, vals in b["ownership_counts"].items()}}
    b = sources[2]["data"]
    hold[b["match"]] = {p["name"].strip().casefold():[p["sel"],p["c"],p["vc"]] for p in b["players"]}
    b = sources[3]["data"]
    hold["sa-w-vs-ind-w-2nd-2026-12-29"] = {name.strip().casefold():[p["sel"],p["c"],p["vc"]] for name,p in b["player_stats"].items()}
    assert len(older)==16 and len(hold)==3 and not set(older)&set(hold)
    # Choose before looking at later outcomes; weight each contest and field.
    tuning = {}
    for alpha in (.25,.5,1.,2.,4.):
        losses = np.mean([check(p,prior({k:v for k,v in older.items() if k!=g},alpha))[0]
                          for g,p in older.items()],axis=0)
        tuning[alpha] = losses
    alpha = min(tuning,key=lambda x:float(np.mean(tuning[x]/[50,5,5])))
    candidate, incumbent = prior(older,alpha), prior(older,1.)
    validation = []
    for match,p in hold.items():
        error, uniform = check(p,candidate)
        baseline,_ = check(p,incumbent)
        validation.append(dict(match=match,players=len(p),mae_pp=error.tolist(),
                               incumbent_mae_pp=baseline.tolist(),uniform_mae_pp=uniform.tolist()))
    metrics = {k:np.mean([v[k] for v in validation],axis=0).tolist()
               for k in ("mae_pp","incumbent_mae_pp","uniform_mae_pp")}
    # Exact candidate activation uses held-out improvement, not in-sample fit.
    eligible=all(x<=y for x,y in zip(metrics["mae_pp"],metrics["incumbent_mae_pp"])) and all(x<y for x,y in zip(metrics["mae_pp"],metrics["uniform_mae_pp"]))
    return dict(schema="disha.hero11-historical-ownership.v2",through="2026-12-29",
                matches=len(older)+len(hold),players=prior({**older,**hold},alpha),
                alpha=alpha,eligible=eligible,holdout_scope="HISTORICAL_OBSERVED_POOL_NOT_FROZEN_PRELOCK",
                fields=FIELDS,prior_training_contests=len(older),holdout_matches=len(hold),
                training_tuning={str(k):v.tolist() for k,v in tuning.items()},validation=metrics,
                holdout=validation,sources=[{k:s[k] for k in ("source","sha256")} for s in sources])


if __name__ == "__main__":
    p=argparse.ArgumentParser();p.add_argument("sources",type=Path);args=p.parse_args()
    print(json.dumps(fit(json.loads(args.sources.read_text())),sort_keys=True,indent=2))
