"""Opening-pair runs predictor, fitted and evaluated on chronologically separated source innings."""
from collections import defaultdict
from datetime import date
import hashlib
import json
from pathlib import Path
import statistics
import zipfile
from .delivery import _eligible


def rows_from_archive(path, styles):
    rows=[];skipped=0
    with zipfile.ZipFile(path) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"): continue
            doc=json.loads(archive.read(name));info=doc["info"]
            if not _eligible(info,"male","T20") or info.get("event",{}).get("name")!="Big Bash League":continue
            day=max(info["dates"]);people=info["registry"]["people"]
            for inning in doc.get("innings",[]):
                if inning.get("super_over"):continue
                try:first=inning["overs"][0]["deliveries"][0]
                except (KeyError,IndexError):continue
                pair={first["batter"],first["non_striker"]}
                if len(pair)!=2:continue
                runs=0;ended=False
                for over in inning["overs"]:
                    for delivery in over["deliveries"]:
                        if {delivery["batter"],delivery["non_striker"]}!=pair:
                            ended=True;break
                        runs+=delivery["runs"]["total"]
                        if any(w["player_out"] in pair for w in delivery.get("wickets",[])):
                            ended=True;break
                    if ended:break
                hands=[styles.get(people.get(name),{}).get("batting_hand") for name in pair]
                group="".join(sorted(hands)) if all(h in ("L","R") for h in hands) else "UNKNOWN"
                rows.append((day,Path(name).stem,group,runs))
                skipped+=group=="UNKNOWN"
    return rows,skipped


def fit(rows,cutoff):
    if not rows:raise ValueError("No observed innings")
    date.fromisoformat(cutoff)
    train=[r for r in rows if r[0]<cutoff];test=[r for r in rows if r[0]>=cutoff and r[2]!="UNKNOWN"]
    if not train or not test:raise ValueError("Chronological train and holdout innings required")
    pooled=statistics.mean(r[3] for r in train)
    groups=defaultdict(list)
    for r in train:
        if r[2]!="UNKNOWN":groups[r[2]].append(r[3])
    # Fixed ten-innings shrinkage; actual category-specific means are never invented.
    estimates={g:{"train_innings":len(v),"mean_runs":(sum(v)+10*pooled)/(len(v)+10)}
               for g,v in groups.items()}
    metrics={}
    for g in ("LL","LR","RR"):
        cohort=[r for r in test if r[2]==g]
        if not cohort or g not in estimates:continue
        pred=estimates[g]["mean_runs"]
        baseline=sum((r[3]-pooled)**2 for r in cohort)/len(cohort)
        mse=sum((r[3]-pred)**2 for r in cohort)/len(cohort)
        metrics[g]={"holdout_innings":len(cohort),"baseline_mse":baseline,"model_mse":mse,
                    "eligible":len(cohort)>=20 and estimates[g]["train_innings"]>=30 and mse<baseline}
    return {"schema":"disha.bbl.opening-pair.v1","cutoff":cutoff,"last_match_date":max(r[0] for r in rows),
            "train_innings":len(train),"known_holdout_innings":len(test),"baseline_mean_runs":pooled,
            "groups":estimates,"evaluation":metrics,"scope":"male BBL, retrospectively linked current source style facts; no causal interpretation"}


def predict(artifact, ids, styles, fixture_date):
    if len(ids)!=2 or len(set(ids))!=2:raise ValueError("Two distinct opening identities required")
    if fixture_date<=artifact["last_match_date"]:
        return {"status":"NO_AS_OF_SAFE_OPENING_MODEL"}
    hands=[styles.get(pid,{}).get("batting_hand") for pid in ids]
    pair="".join(sorted(hands)) if all(h in ("L","R") for h in hands) else None
    metrics=artifact["evaluation"].get(pair,{})
    accepted=metrics.get("eligible") is True
    return {"status":"HELDOUT_IMPROVED_OPENING_PAIR_ESTIMATE" if accepted else "POOLED_BASELINE_ONLY",
            "player_ids":ids,"handedness_pair":pair,
            "expected_opening_partnership_runs":artifact["groups"][pair]["mean_runs"] if accepted else artifact["baseline_mean_runs"],
            "holdout":metrics or None,"model_source_sha256":artifact.get("archive_sha256")}


def load_model():
    artifact=json.loads(Path(__file__).with_name("opening_pair_model.json").read_text())
    styles=Path(__file__).with_name("player_styles_verified.csv")
    if (artifact.get("schema")!="disha.bbl.opening-pair.v1"
            or hashlib.sha256(styles.read_bytes()).hexdigest()!=artifact.get("style_registry_sha256")):
        raise ValueError("Opening pair model style binding mismatch")
    return artifact


def summarize_pairs(pairs,fixture_date):
    from .player_styles import load_verified_styles
    artifact=load_model();styles=load_verified_styles()
    output={}
    for side,counts in pairs.items():
        preds=[(count,predict(artifact,key.split("|"),styles,fixture_date)) for key,count in counts.items()]
        valid=[(count,p) for count,p in preds if p.get("expected_opening_partnership_runs") is not None]
        n=sum(count for count,_ in valid)
        output[side]={"status":"ESTIMATED_FROM_SIMULATED_OPENING_ORDERS" if n else "NO_AS_OF_SAFE_OPENING_MODEL",
                      "opening_draws":sum(count for count,_ in preds),
                      "heldout_improved_draws":sum(count for count,p in valid if p["status"]=="HELDOUT_IMPROVED_OPENING_PAIR_ESTIMATE"),
                      "expected_opening_partnership_runs":sum(count*p["expected_opening_partnership_runs"] for count,p in valid)/n if n else None,
                      "pairs":[{**p,"draws":count} for count,p in preds],
                      "source_archive_sha256":artifact["archive_sha256"],
                      "style_registry_sha256":artifact["style_registry_sha256"]}
    return output


def train_file(archive,styles_file,output,cutoff):
    from .player_styles import load_verified_styles
    rows,unknown=rows_from_archive(archive,load_verified_styles(styles_file))
    artifact=fit(rows,cutoff)
    artifact.update({"archive_sha256":hashlib.sha256(Path(archive).read_bytes()).hexdigest(),
                     "style_registry_sha256":hashlib.sha256(Path(styles_file).read_bytes()).hexdigest(),
                     "unknown_style_innings":unknown,"total_innings":len(rows)})
    Path(output).write_text(json.dumps(artifact,sort_keys=True,indent=2)+"\n")
    return artifact
