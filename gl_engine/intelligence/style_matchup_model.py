"""Retrospective BBL style-matchup classifier with chronological log-loss evaluation."""
from collections import Counter,defaultdict
import hashlib
import json
import math
from pathlib import Path
import zipfile

from .delivery import OUTCOMES, classify, format_phase, _eligible


def fit_archive(archive_file, styles_file, cutoff):
    from .player_styles import load_verified_styles
    styles=load_verified_styles(styles_file)
    train=defaultdict(Counter);holdout=defaultdict(Counter);baseline=defaultdict(Counter)
    covered=Counter();unknown=Counter()
    dates=[]
    with zipfile.ZipFile(archive_file) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):continue
            doc=json.loads(archive.read(name));info=doc["info"]
            if not _eligible(info,"male","T20") or info.get("event",{}).get("name")!="Big Bash League":continue
            day=max(info["dates"]);dates.append(day);people=info["registry"]["people"]
            split="train" if day<cutoff else "holdout"
            for inning in doc.get("innings",[]):
                if inning.get("super_over"):continue
                free_hit=False
                for over in inning.get("overs",[]):
                    phase=format_phase(over["over"],"T20")
                    for row in over["deliveries"]:
                        result=classify(row)
                        was_free_hit=free_hit
                        extras=row.get("extras",{})
                        free_hit="noballs" in extras or (free_hit and "wides" in extras)
                        if was_free_hit or result not in OUTCOMES:continue
                        if split=="train":baseline[phase][result]+=1
                        b=styles.get(people.get(row["batter"]),{}).get("batting_hand")
                        s=styles.get(people.get(row["bowler"]),{}).get("bowling_style")
                        if not b or not s:unknown[split]+=1;continue
                        covered[split]+=1
                        (train if split=="train" else holdout)[b+"|"+s+"|"+phase][result]+=1
    def probs(c):
        n=sum(c.values())+.5*len(OUTCOMES)
        return {o:(c[o]+.5)/n for o in OUTCOMES}
    pooled={phase:probs(c) for phase,c in baseline.items()}
    groups={}
    for key,h in sorted(train.items()):
        phase=key.split("|")[-1];base=pooled[phase];n=sum(h.values())
        p={o:(h[o]+100*base[o])/(n+100) for o in OUTCOMES}
        t=holdout[key];m=sum(t.values())
        loss=lambda q:-sum(t[o]*math.log(q[o]) for o in OUTCOMES)/m if m else None
        model_loss,base_loss=loss(p),loss(base)
        groups[key]={"train_deliveries":n,"holdout_deliveries":m,"baseline_log_loss":base_loss,
                     "model_log_loss":model_loss,"eligible":n>=200 and m>=50 and model_loss<base_loss,
                     "probabilities":p}
    return {"schema":"disha.bbl.style-matchup.v1","cutoff":cutoff,"last_match_date":max(dates),
            "archive_sha256":hashlib.sha256(Path(archive_file).read_bytes()).hexdigest(),
            "style_registry_sha256":hashlib.sha256(Path(styles_file).read_bytes()).hexdigest(),
            "covered_classified_deliveries":dict(covered),"unlabelled_classified_deliveries":dict(unknown),
            "baseline":pooled,"groups":groups}


def load_model():
    model=json.loads(Path(__file__).with_name("style_matchup_model.json").read_text())
    if (model.get("schema")!="disha.bbl.style-matchup.v1"
            or hashlib.sha256(Path(__file__).with_name("player_styles_verified.csv").read_bytes()).hexdigest()!=model["style_registry_sha256"]):
        raise ValueError("Style matchup artifact binding mismatch")
    return model


def matchup(model,hand,style,phase,fixture_date):
    if fixture_date<=model["last_match_date"]:return {"status":"NO_AS_OF_SAFE_STYLE_MODEL"}
    group=model["groups"].get(f"{hand}|{style}|{phase}",{})
    accepted=group.get("eligible") is True
    return {"status":"HELDOUT_IMPROVED_STYLE_ESTIMATE" if accepted else "PHASE_BASELINE_ONLY",
            "probabilities":group["probabilities"] if accepted else model["baseline"][phase],
            "train_deliveries":group.get("train_deliveries",0),
            "holdout_deliveries":group.get("holdout_deliveries",0),
            "baseline_log_loss":group.get("baseline_log_loss"),"model_log_loss":group.get("model_log_loss")}


def fixture_matchups(ids,by,fixture_date):
    from .player_styles import load_verified_styles
    styles=load_verified_styles();model=load_model();groups=set()
    player_evidence={}
    for pid in ids:
        row=styles.get(pid)
        if row:player_evidence[pid]={k:row[k] for k in ("batting_hand","bowling_style","source_url","response_sha256","observed_at")}
    for a in ids:
        for b in ids:
            if by[a]["side"]==by[b]["side"]:continue
            hand=styles.get(a,{}).get("batting_hand");style=styles.get(b,{}).get("bowling_style")
            if hand and style:groups.add((hand,style))
    return {"source_player_styles":player_evidence,"archive_sha256":model["archive_sha256"],
            "covered_classified_deliveries":model["covered_classified_deliveries"],
            "estimates":{f"{hand}|{style}|{phase}":matchup(model,hand,style,phase,fixture_date)
                         for hand,style in sorted(groups) for phase in sorted(model["baseline"])},
            "serving_note":"Ordinary non-free-hit deliveries, standard phase bands; separate observed-style estimates. Incumbent joint score simulation weights unchanged."}
