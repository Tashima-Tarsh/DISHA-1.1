"""Chronological IPL team-level recorded Impact Player event research.

This predicts whether Cricsheet records an Impact Player event for a team,
conditional on batting order. It is not a substitute nomination model.
"""
from collections import Counter
from datetime import date
from pathlib import Path
import hashlib
import json
import math

from .delivery import _documents, _eligible

VERSION = "disha.ipl-recorded-activation.v1"
GROUPS = ("bat_first", "chase")


def observations(source, *, cutoff):
    cutoff=date.fromisoformat(cutoff)
    seen=set()
    rows=[]
    excluded=Counter()
    for mid,raw in _documents(source):
        doc=json.loads(raw)
        info=doc.get("info",{})
        if not _eligible(info,"male","T20") or info.get("event",{}).get("name")!="Indian Premier League":
            excluded["scope_or_conditions"]+=1
            continue
        if not info.get("dates") or not doc.get("meta",{}).get("created"):
            excluded["unknown_availability"]+=1
            continue
        day=max(date.fromisoformat(d) for d in info["dates"])
        available=max(day,date.fromisoformat(doc["meta"]["created"]))
        if day.year<2023 or available>=cutoff:
            excluded["outside_impact_era_or_cutoff"]+=1
            continue
        innings=[x for x in doc.get("innings",[]) if not x.get("super_over")]
        teams=info.get("teams",[])
        if len(innings)!=2 or len(teams)!=2 or {x.get("team") for x in innings}!=set(teams) or not info.get("outcome",{}).get("winner") and info.get("outcome",{}).get("result")!="tie":
            excluded["incomplete_match"]+=1
            continue
        active=set()
        invalid=False
        for inn in innings:
            for over in inn.get("overs",[]):
                for delivery in over.get("deliveries",[]):
                    for ev in delivery.get("replacements",{}).get("match",[]):
                        if ev.get("reason")!="impact_player":continue
                        team=ev.get("team")
                        if team not in teams or team in active:
                            invalid=True
                        else:active.add(team)
        if invalid:
            excluded["ambiguous_team_activation"]+=1
            continue
        if mid in seen:raise ValueError("Duplicate match identity")
        seen.add(mid)
        for group,inn in zip(GROUPS,innings):
            rows.append({"match_id":mid,"match_date":day.isoformat(),"available":available.isoformat(),
                         "group":group,"recorded_activation":int(inn["team"] in active)})
    return rows,dict(excluded)


def _fit(rows):
    if not rows:raise ValueError("Empty fitting cohort")
    n=len(rows); k=sum(r["recorded_activation"] for r in rows)
    # Beta(1,1) smoothing fixed in advance.
    base=(k+1)/(n+2)
    probabilities={}
    counts={}
    for group in GROUPS:
        part=[r for r in rows if r["group"]==group]
        if not part:raise ValueError("Missing batting-order group")
        positive=sum(r["recorded_activation"] for r in part)
        probabilities[group]=(positive+1)/(len(part)+2)
        counts[group]={"team_matches":len(part),"recorded_positive":positive}
    return base,probabilities,counts


def _evaluate(rows, base, probabilities):
    if not rows:raise ValueError("Empty evaluation cohort")
    result={}
    for name in ("pooled","conditional"):
        p=[base if name=="pooled" else probabilities[r["group"]] for r in rows]
        y=[r["recorded_activation"] for r in rows]
        result[name]={"brier":sum((a-b)**2 for a,b in zip(p,y))/len(y),
                      "log_loss":-sum(b*math.log(a)+(1-b)*math.log1p(-a) for a,b in zip(p,y))/len(y)}
    result.update(matches=len({r["match_id"] for r in rows}),team_matches=len(rows),
                  recorded_positives=sum(r["recorded_activation"] for r in rows))
    return result


def train_evaluate(source, *, cutoff="2026-12-18"):
    """Fixed chronological splits: 2023–24 fit, 2025 validation, 2026 test."""
    rows,excluded=observations(source,cutoff=cutoff)
    def window(start,end):
        return [r for r in rows if start<=r["match_date"]<end and r["available"]<end]
    train=window("2023-01-01","2025-01-01")
    valid=window("2025-01-01","2026-01-01")
    test=window("2026-01-01",cutoff)
    ids=[{r["match_id"] for r in s} for s in (train,valid,test)]
    if any(ids[i]&ids[j] for i in range(3) for j in range(i)):raise ValueError("Overlapping cohorts")
    base,probs,counts=_fit(train)
    validation=_evaluate(valid,base,probs)
    selected="conditional" if validation["conditional"]["brier"]<validation["pooled"]["brier"] else "pooled"
    # No refitting or selection on test.
    evaluation=_evaluate(test,base,probs)
    return {"schema_version":VERSION,"status":"RESEARCH_CANDIDATE_NOT_PROMOTED",
            "target":"TEAM_HAS_RECORDED_IMPACT_PLAYER_EVENT",
            "competition":"IPL","gender":"male","format":"T20","cutoff":cutoff,
            "archive_sha256":hashlib.sha256(Path(source).read_bytes()).hexdigest(),
            "fit_matches":len(ids[0]),"fit_counts":counts,"pooled_probability":base,
            "conditional_probabilities":probs,"selected_on_validation":selected,
            "validation":validation,"test":evaluation,"excluded":excluded,
            "cohort_match_ids":{"fit":sorted(ids[0]),"validation":sorted(ids[1]),"test":sorted(ids[2])},
            "limitations":["Absence of a recorded event is not proof that no substitution occurred.",
                           "No historical nomination lists; no player-specific activation probabilities.",
                           "Fixed batting-order feature, no live state or forecast weather.",
                           "Research only; no change to serving player roster or fantasy projections."]}


def activation_probabilities(artifact, *, fixture_date):
    if artifact.get("schema_version")!=VERSION or artifact.get("status")!="RESEARCH_CANDIDATE_NOT_PROMOTED":
        raise ValueError("Expected nonpromoted activation research artifact")
    if date.fromisoformat(fixture_date)<date.fromisoformat(artifact["cutoff"]):
        raise ValueError("Fixture precedes artifact evidence cutoff")
    selected=artifact["selected_on_validation"]
    if selected not in ("pooled","conditional"):raise ValueError("Unknown selected candidate")
    out={g:artifact["pooled_probability"] if selected=="pooled" else artifact["conditional_probabilities"][g] for g in GROUPS}
    if any(type(p) not in (float,int) or not math.isfinite(p) or not 0<p<1 for p in out.values()):
        raise ValueError("Invalid activation probability")
    return {"status":"RESEARCH_ONLY_RECORDED_TEAM_EVENT","probabilities":out,
            "player_specific":False,"applied_to_simulation":False}
