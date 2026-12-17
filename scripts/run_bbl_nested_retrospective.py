"""Nested chronological retrospective BBL delivery validation.

Uses only the supplied previously exposed archive. Never an independent
confirmation protocol. Each outer season is untouched by fitting for that fold,
but not independent of previous project research.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

import numpy as np
from gl_engine.intelligence.delivery import OUTCOMES, classify, format_phase

K = len(OUTCOMES)
WICKET = OUTCOMES.index("WICKET")
ALPHAS = (25., 100., 400.)


def read_archive(path):
    records = []
    with zipfile.ZipFile(path) as z:
        seen = set()
        for name in sorted(z.namelist()):
            mid = Path(name).stem
            if not name.endswith(".json") or not mid.isdecimal():
                continue
            if mid in seen:
                raise ValueError("Duplicate match")
            seen.add(mid)
            raw = z.read(name)
            doc = json.loads(raw)
            i = doc["info"]
            if i.get("event", {}).get("name") != "Big Bash League" or i.get("gender") != "male":
                raise ValueError("Archive must contain men's BBL only")
            if not i.get("dates") or not doc.get("meta", {}).get("created"):
                continue
            day = min(i["dates"])
            available = max(max(i["dates"]), doc["meta"]["created"])
            date.fromisoformat(day)
            date.fromisoformat(available)
            people = i.get("registry", {}).get("people", {})
            rows = []
            for innings in doc.get("innings", []):
                if innings.get("super_over"):
                    continue
                free_hit = False
                for over in innings.get("overs", []):
                    phase = format_phase(over["over"], "T20")
                    for ball in over["deliveries"]:
                        y = classify(ball)
                        extra = ball.get("extras", {})
                        if y is not None and not (free_hit and y == "WICKET"):
                            bat, bowl = people.get(ball["batter"]), people.get(ball["bowler"])
                            if bat and bowl:
                                rows.append((phase, free_hit, bat, bowl, OUTCOMES.index(y)))
                        free_hit = "noballs" in extra or (free_hit and "wides" in extra)
            if rows:
                records.append({"id": mid, "season": str(i["season"]), "day": day,
                                "available": available, "hash": hashlib.sha256(raw).hexdigest(), "rows": rows})
    return records


def prior_matches(matches, cutoff):
    return [m for m in matches if m["day"] < cutoff and m["available"] < cutoff]


class FrequencyModel:
    def __init__(self, matches):
        self.base = defaultdict(lambda: np.zeros(K))
        self.batter = defaultdict(lambda: np.zeros(K))
        self.bowler = defaultdict(lambda: np.zeros(K))
        for m in matches:
            for phase, hit, bat, bowl, y in m["rows"]:
                self.base[(phase, hit)][y] += 1
                self.batter[(phase, hit, bat)][y] += 1
                self.bowler[(phase, hit, bowl)][y] += 1
        self.cache = {}

    def predict(self, phase, hit, bat, bowl, alpha):
        key = (phase, hit, bat, bowl, alpha)
        if key in self.cache:
            return self.cache[key]
        p = self.base[(phase, hit)].copy() + .5
        if hit:
            p[WICKET] = 0.
        p /= p.sum()
        if alpha is not None:
            a = self.batter[(phase, hit, bat)]
            b = self.bowler[(phase, hit, bowl)]
            pa = (a + alpha*p) / (a.sum() + alpha)
            pb = (b + alpha*p) / (b.sum() + alpha)
            # Shrink both conditional estimates to the phase/free-hit prior.
            p = (pa + pb) / 2
        self.cache[key] = p
        return p


def evaluate(model, matches, alpha, retain=False):
    result = []
    for m in matches:
        losses=[]; briers=[]; losses0=[]; briers0=[]; rows=[]
        for phase, hit, bat, bowl, y in m["rows"]:
            p=model.predict(phase,hit,bat,bowl,alpha)
            q=model.predict(phase,hit,bat,bowl,None)
            losses.append(-np.log(max(p[y],1e-15)))
            losses0.append(-np.log(max(q[y],1e-15)))
            briers.append(np.dot(p,p)-2*p[y]+1)
            briers0.append(np.dot(q,q)-2*q[y]+1)
            if retain:rows.append([int(y),p.tolist(),q.tolist()])
        result.append({"match_id":m["id"],"season":m["season"],"date":m["day"],
                       "deliveries":len(losses),"log_loss":float(np.mean(losses)),
                       "brier":float(np.mean(briers)),"baseline_log_loss":float(np.mean(losses0)),
                       "baseline_brier":float(np.mean(briers0)),**({"predictions":rows} if retain else {})})
    return result


def metrics(rows):
    return {k:float(np.mean([r[k] for r in rows])) for k in
            ("log_loss","brier","baseline_log_loss","baseline_brier")}


def paired_ci(rows, seed=42):
    rng=np.random.default_rng(seed)
    ids=[r["match_id"] for r in rows]
    if len(set(ids))!=len(ids):raise ValueError("Duplicate outer holdout ID")
    samples=rng.integers(0,len(rows),(2000,len(rows)))
    result={}
    for key in ("log_loss","brier"):
        delta=np.asarray([r[key]-r["baseline_"+key] for r in rows])
        result[key]={"mean_difference":float(delta.mean()),"ci95":np.percentile(delta[samples].mean(axis=1),[2.5,97.5]).tolist()}
    return result


def reliability(rows):
    bins=np.zeros((K,10,3),dtype=float)
    for match in rows:
        for y,p,_ in match["predictions"]:
            for k,v in enumerate(p):
                b=min(int(v*10),9)
                bins[k,b]+= (1,v,float(k==y))
    return [{"outcome":OUTCOMES[k],"lower":b/10,"count":int(n),
             "mean_probability":float(s/n),"observed_frequency":float(h/n)}
            for k in range(K) for b in range(10) for n,s,h in [bins[k,b]] if n]


def run(matches, *, max_outer_folds=None):
    groups=defaultdict(list)
    for m in matches:groups[m["season"]].append(m)
    seasons=sorted(groups,key=lambda s:min(m["day"] for m in groups[s]))
    outer=[]; folds=[]
    start=2 if max_outer_folds is None else max(2,len(seasons)-max_outer_folds)
    for i in range(start,len(seasons)):
        season=seasons[i]; inner=seasons[i-1]
        test=groups[season]; validation=groups[inner]
        cutoff=min(m["day"] for m in test)
        inner_cutoff=min(m["day"] for m in validation)
        old=[m for s in seasons[:i-1] for m in groups[s]]
        inner_train=prior_matches(old,inner_cutoff)
        # Inner validation outcomes must be available before outer prediction.
        inner_validation=prior_matches(validation,cutoff)
        final_train=prior_matches([m for s in seasons[:i] for m in groups[s]],cutoff)
        if not inner_train or not inner_validation or not final_train:continue
        inner_model=FrequencyModel(inner_train)
        trials={str(a):metrics(evaluate(inner_model,inner_validation,a)) for a in ALPHAS}
        qualifying=[a for a in ALPHAS if trials[str(a)]["log_loss"]<trials[str(a)]["baseline_log_loss"]
                    and trials[str(a)]["brier"]<trials[str(a)]["baseline_brier"]]
        selected=min(qualifying,key=lambda a:trials[str(a)]["log_loss"]) if qualifying else None
        assert not {m["id"] for m in final_train}&{m["id"] for m in test}
        holdout=evaluate(FrequencyModel(final_train),test,selected,retain=True)
        outer.extend(holdout)
        folds.append({"season":season,"cutoff":cutoff,"inner_season":inner,
                      "inner_training_ids":[m["id"] for m in inner_train],
                      "inner_validation_ids":[m["id"] for m in inner_validation],
                      "training_ids":[m["id"] for m in final_train],
                      "test_ids":[m["id"] for m in test],"selected_alpha":selected,
                      "inner_metrics":trials,"outer_metrics":metrics(holdout)})
    if not outer:raise ValueError("No eligible retrospective folds")
    report={"schema_version":"disha.bbl.nested-retrospective.v1",
            "status":"RETROSPECTIVE_NOT_INDEPENDENT_CONFIRMATION","promotion":False,
            "scoring_scope":"nine represented delivery events; equal-match-weight proper scores",
            "availability_scope":"Cricsheet file creation date is conservative proxy, not independently timestamped source publication",
            "matches":len(outer),"deliveries":sum(r["deliveries"] for r in outer),
            "folds":folds,"metrics":metrics(outer),"paired_match_bootstrap":paired_ci(outer),
            "reliability":reliability(outer)}
    return report,outer


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True);p.add_argument("--output",required=True)
    args=p.parse_args();out=Path(args.output);out.mkdir(exist_ok=False,parents=True)
    report,rows=run(read_archive(args.archive))
    report["archive_sha256"]=hashlib.sha256(Path(args.archive).read_bytes()).hexdigest()
    report["classifier_sha256"]=hashlib.sha256(Path(__import__("gl_engine.intelligence.delivery",fromlist=["__file__"]).__file__).read_bytes()).hexdigest()
    with gzip.open(out/"out-of-fold.json.gz","wt",encoding="utf-8") as f:json.dump(rows,f,allow_nan=False)
    report["oof_sha256"]=hashlib.sha256((out/"out-of-fold.json.gz").read_bytes()).hexdigest()
    (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print(json.dumps({k:v for k,v in report.items() if k not in ("folds","reliability")}|{"seasons":len(report["folds"])}))
if __name__=="__main__":main()
