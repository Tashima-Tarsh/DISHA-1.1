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

EXPECTED_REVISION = "e565ac9c0add76c9514c687bb7b45972a2816515"
EXPECTED_MANIFEST_SHA256 = "f7e1668402f2d3e44376f98cd932edcde02258fa0ef508f1e070091175138b81"
EXPECTED_ROW_SHA256 = {
    "male": "9e974cc0a198048d689901dbb180dde08198c5b3b5510923d2d228fa453b1c14",
    "female": "49fc576ba49dd91d45536247216ba89df8c8f38e11107f32f83f5908eb7f74ab",
}
EXPECTED_TRAJECTORIES_PER_MATCH = 40


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_rows(path, *, expected_sha256=None):
    raw = path.read_bytes()
    if expected_sha256 is not None and digest(raw) != expected_sha256:
        raise ValueError("Frozen rows SHA-256 mismatch: " + path.name)
    rows = [json.loads(line) for line in raw.splitlines() if line.strip()]
    ids = [r["match_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate match IDs")
    return rows


def validate_rows(rows, source, gender):
    """Fail closed on incomplete, non-chronological or mismatched evidence."""
    required = {"match_id", "date", "league", "split", "audited", "player_ids", "roles",
                "team_totals", "wickets", "players", "actual_team_totals", "actual_wickets",
                "actual_players", "winner"}
    dates = defaultdict(list)
    for row in rows:
        if not required <= set(row):
            raise ValueError("Missing frozen row fields for " + str(row.get("match_id")))
        if row["split"] not in ("fit", "calibration", "test"):
            raise ValueError("Invalid split for " + row["match_id"])
        if row["audited"] != EXPECTED_TRAJECTORIES_PER_MATCH:
            raise ValueError("Incomplete trajectories for " + row["match_id"])
        if len(row["player_ids"]) != 22 or len(set(row["player_ids"])) != 22:
            raise ValueError("Distinct player IDs required for " + row["match_id"])
        if len(row["roles"]) != 22:
            raise ValueError("Role count mismatch for " + row["match_id"])
        for key in ("team_totals", "wickets", "players"):
            _samples(row, key)
        dates[row["split"]].append(row["date"])
    for split in ("fit", "calibration", "test"):
        if not dates[split]:
            raise ValueError("Missing split: " + split)
    if not max(dates["fit"]) < min(dates["calibration"]):
        raise ValueError("Fit/calibration chronology overlap")
    if not max(dates["calibration"]) < min(dates["test"]):
        raise ValueError("Calibration/test chronology overlap")
    inventory = source["inventory"]
    counts = {split: len(dates[split]) for split in ("fit", "calibration", "test")}
    if inventory["simulated_matches"] != len(rows):
        raise ValueError("Inventory match count mismatch for " + gender)
    if inventory["trajectories"] != sum(row["audited"] for row in rows):
        raise ValueError("Inventory trajectory count mismatch for " + gender)
    if source["match_counts"] != counts:
        raise ValueError("Manifest split count mismatch for " + gender)
    return {"gender": gender, "matches": len(rows), "split_matches": counts,
            "date_ranges": {split: [min(dates[split]), max(dates[split])] for split in counts},
            "trajectories": sum(row["audited"] for row in rows),
            "chronology_verified": True, "inventory_verified": True}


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
            if k not in prior:
                raise ValueError("Frozen manifest missing metric: "+key+" "+k)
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
    manifest_raw = a.manifest.read_bytes()
    if digest(manifest_raw) != EXPECTED_MANIFEST_SHA256:
        raise ValueError("Frozen manifest SHA-256 mismatch")
    manifest=json.loads(manifest_raw)
    if manifest.get("revision") != EXPECTED_REVISION:
        raise ValueError("Frozen manifest revision mismatch")
    if manifest.get("trajectories_per_match") != EXPECTED_TRAJECTORIES_PER_MATCH:
        raise ValueError("Frozen trajectory protocol mismatch")
    rows = {g: read_rows(getattr(a, g), expected_sha256=EXPECTED_ROW_SHA256[g])
            for g in ("male", "female")}
    validation = {g: validate_rows(rows[g], manifest["results"][g], g)
                  for g in ("male", "female")}
    result={"schema":"disha.t20.frozen-sample-diagnostic.v1","scope":"Existing AWS samples, retrospective temporal test; no new training.",
            "source_sha256":{k:digest(getattr(a,k).read_bytes()) for k in ("manifest","male","female")},
            "authentication":{"manifest_sha256_verified":True,"row_sha256_verified":True,
                              "expected_revision":EXPECTED_REVISION,"rows":validation},
            "results":{g:evaluate(rows[g],manifest["results"][g]) for g in ("male","female")}}
    a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")


if __name__=="__main__":
    main()
