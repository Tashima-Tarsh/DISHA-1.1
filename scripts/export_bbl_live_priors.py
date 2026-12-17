"""Export immutable JSON research priors for the live BBL backend."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import zipfile
from scripts.run_chronological_full_match_pilot import Priors, doc, digest
from scripts.evaluate_bbl_fantasy_shrinkage import prior_points

def export(archive, folds):
    fold=json.loads(Path(folds).read_bytes())["folds"][-1]
    if fold["cutoff"]!="2025-12-14" or len(fold["training_ids"])!=618 or set(fold["training_ids"]) & set(fold["test_ids"]):
        raise ValueError("Frozen BBL development fold mismatch")
    with zipfile.ZipFile(archive) as z:
        p=Priors(z,fold,"T20")
        points,pop,used,excluded=prior_points(z,fold)
        names={}
        for mid in fold["training_ids"]:
            for name,pid in doc(z,mid)["info"]["registry"]["people"].items():
                names.setdefault(pid,set()).add(name)
    def table(d):return [[list(k),v.tolist()] for k,v in sorted(d.items())]
    return {"schema_version":"disha.bbl.live-research-priors.v1","cutoff":fold["cutoff"],"alpha":fold["selected_alpha"],
            "archive_sha256":digest(archive),"fold_sha256":digest(folds),"training_ids":fold["training_ids"],
            "prior_scoring_matches":len(used),"prior_scoring_exclusions":excluded,"positions":{k:v.tolist() for k,v in p.positions.items()},
            "balls":dict(p.balls),"appearances":dict(p.appearances),"catches":dict(p.catches),"stumps":dict(p.stumps),
            "dismissals":{k:dict(v) for k,v in p.dismissals.items()},"base":table(p.frequency.base),
            "batter":table(p.frequency.batter),"bowler":table(p.frequency.bowler),
            "player_points":dict(points),"population_points":pop,"names":{k:sorted(v) for k,v in names.items()},
            "scope":"FROZEN_DEVELOPMENT_RESEARCH_ALL_BAT_NOT_CERTIFIED"}

def main():
    p=argparse.ArgumentParser()
    for k in ("archive","folds","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();d=export(a.archive,a.folds);raw=gzip.compress(json.dumps(d,sort_keys=True,separators=(",",":"),allow_nan=False).encode(),mtime=0)
    with Path(a.output).open("xb") as f:f.write(raw)
    print(json.dumps({"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"players":len(d["names"]),"prior_scoring_matches":d["prior_scoring_matches"],"cutoff":d["cutoff"]}))
if __name__=="__main__":main()
