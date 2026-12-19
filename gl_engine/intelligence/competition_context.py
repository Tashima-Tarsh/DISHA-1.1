"""Point-in-time descriptive competition context from Cricsheet JSON archives."""
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import hashlib
import json
import numpy as np
from .delivery import _documents, _eligible, classify, format_phase, OUTCOMES, venue_key

VERSION = "disha.competition-context.v1"

def build_context(source, *, competition, gender, match_format, cutoff):
    if (competition,match_format) not in (("IPL","T20"),("ILT20","T20"),("ODI","ODI")):
        raise ValueError("Unsupported competition scope")
    source = Path(source)
    cutoff = date.fromisoformat(cutoff) if isinstance(cutoff,str) else cutoff
    if gender not in ("male","female") or not isinstance(cutoff,date):
        raise ValueError("Explicit gender and cutoff required")
    players = {}
    venues = {}
    pairs = defaultdict(Counter)
    matches = {}
    availability = []
    excluded = Counter()
    substitutions = []
    def player(pid):
        return players.setdefault(pid,{"positions":[0]*11,"bat_innings":0,
                                        "roster_innings":0,"bowling_innings":0,"legal_balls":0})
    for mid,raw in _documents(source):
        doc=json.loads(raw)
        info=doc.get("info",{})
        if not _eligible(info,gender,match_format):
            excluded["format_or_conditions"]+=1
            continue
        event_names={"IPL":"Indian Premier League","ILT20":"International League T20"}
        if competition in event_names and info.get("event",{}).get("name")!=event_names[competition]:
            excluded["competition"]+=1
            continue
        created=doc.get("meta",{}).get("created")
        if not created:
            excluded["unknown_availability"]+=1
            continue
        available=max(date.fromisoformat(created),*(date.fromisoformat(x) for x in info["dates"]))
        if available>=cutoff:
            excluded["cutoff"]+=1
            continue
        if mid in matches:
            raise ValueError("Duplicate match ID")
        matches[mid]=hashlib.sha256(raw).hexdigest()
        availability.append(available)
        people=info["registry"]["people"]
        venue=venue_key(info.get("venue") or "")
        if not venue:
            raise ValueError("Missing venue")
        v=venues.setdefault(venue,{"matches":0,"first_innings_runs":[],"phases":defaultdict(Counter)})
        v["matches"]+=1
        for index,inn in enumerate(doc.get("innings",[])):
            if inn.get("super_over"):
                continue
            order=[]
            legal=Counter()
            runs=0
            for over in inn["overs"]:
                ph=format_phase(over["over"],match_format)
                for delivery_index,row in enumerate(over["deliveries"]):
                    if competition=="IPL":
                        for ev in row.get("replacements",{}).get("match",[]):
                            if ev.get("reason")=="impact_player":
                                incoming=people.get(ev.get("in")); outgoing=people.get(ev.get("out"))
                                if not incoming or not outgoing or incoming==outgoing or ev.get("team") not in info["teams"]:
                                    excluded["unresolved_impact_events"]+=1
                                    continue
                                substitutions.append({"match_id":mid,"date":max(info["dates"]),"team":ev["team"],
                                    "innings":index+1,"over":over["over"],"delivery_index":delivery_index,
                                    "incoming_id":incoming,"outgoing_id":outgoing})
                    bat,bowl=people[row["batter"]],people[row["bowler"]]
                    for pid in (bat,people[row["non_striker"]]):
                        if pid not in order:order.append(pid)
                    ex=row.get("extras",{})
                    if "wides" not in ex and "noballs" not in ex:
                        legal[bowl]+=1
                    runs+=row["runs"]["total"]
                    event=classify(row)
                    if event in OUTCOMES:
                        v["phases"][ph][event]+=1
                        pairs[bat+"|"+bowl+"|"+ph][event]+=1
            if index==0:
                v["first_innings_runs"].append(runs)
            if len(order)<=11:
                for pos,pid in enumerate(order):
                    p=player(pid)
                    p["positions"][pos]+=1
                    p["bat_innings"]+=1
            opposition=[people[name] for side,names in info.get("players",{}).items()
                        if side!=inn["team"] for name in names]
            if len(opposition) in (11,12) and len(set(opposition))==len(opposition) and set(legal)<=set(opposition):
                for pid in opposition:
                    p=player(pid)
                    p["roster_innings"]+=1
                    p["legal_balls"]+=legal[pid]
                    p["bowling_innings"]+=int(legal[pid]>0)
    if not matches:
        raise ValueError("No point-in-time competition records")
    for v in venues.values():
        v["first_innings_quantiles"]=np.quantile(v.pop("first_innings_runs"),[.1,.5,.9]).tolist() if v["first_innings_runs"] else None
    return {"schema_version":VERSION,"status":"DESCRIPTIVE_RESEARCH_NOT_CALIBRATED",
            "competition":competition,"gender":gender,"format":match_format,
            "cutoff":cutoff.isoformat(),"available_through":max(availability).isoformat(),
            "archive_sha256":hashlib.sha256(source.read_bytes()).hexdigest(),
            "matches":matches,"excluded":dict(excluded),"players":players,"venues":venues,
            "matchups":dict(pairs),"observed_impact_events":substitutions,"limitations":["Nine representable outcomes; excluded compound events",
              "Roster workload denominator may include designated participants",
              "ODI scope pools competitions; not event-specific",
              "Venue and matchup counts are descriptive, not causal coefficients",
              "Observed impact events are retrospective; no nomination or activation probability is inferred"]}

def read_context(path, *, expected_sha256, fixture_date, gender, match_format, competition):
    raw=Path(path).read_bytes()
    if not expected_sha256 or hashlib.sha256(raw).hexdigest()!=expected_sha256:
        raise ValueError("Competition context hash mismatch")
    obj=json.loads(raw)
    if (obj["schema_version"]!=VERSION or obj["gender"]!=gender or
        obj["format"]!=match_format or obj["competition"]!=competition):
        raise ValueError("Competition context scope mismatch")
    if date.fromisoformat(obj["cutoff"])>fixture_date or date.fromisoformat(obj["available_through"])>=fixture_date:
        raise ValueError("Competition context violates fixture cutoff")
    return obj

def opportunity_context(context, ids, pooled_logits, pooled_weights):
    """Transparent ten-innings shrinkage to historical pooled workload and positions."""
    logits=np.array(pooled_logits,float,copy=True)
    weights=np.array(pooled_weights,float,copy=True)
    counts=[]
    for i,pid in enumerate(ids):
        p=context["players"].get(pid,{})
        positions=np.asarray(p.get("positions",[0]*11),float)
        n=p.get("roster_innings",0)
        if positions.shape!=(11,) or np.any(positions<0) or n<0:
            raise ValueError("Invalid competition opportunity evidence")
        prior=np.exp(logits[i]-max(logits[i]))
        prior/=prior.sum()
        logits[i]=np.log((positions+10*prior)/(positions.sum()+10))
        weights[i]=(p.get("legal_balls",0)+10*weights[i])/(n+10)
        counts.append({"id":pid,"competition_batting_innings":p.get("bat_innings",0),
                       "competition_roster_innings":n,"competition_bowling_innings":p.get("bowling_innings",0)})
    return logits,weights,counts


def fixture_context_summary(context, sides, venue):
    """Report observed phase-specific evidence for the actual fixture identities."""
    ids={p["id"]:side for side,players in sides.items() for p in players}
    pairs=[]
    for key,counts in context.get("matchups",{}).items():
        bat,bowl,phase=key.split("|")
        if bat in ids and bowl in ids and ids[bat]!=ids[bowl]:
            pairs.append({"batter_id":bat,"bowler_id":bowl,"phase":phase,
                          "represented_deliveries":sum(counts.values()),"outcomes":dict(counts)})
    pairs.sort(key=lambda p:(p["batter_id"],p["bowler_id"],p["phase"]))
    events=context.get("observed_impact_events",[])
    impact=[e for e in events if e["incoming_id"] in ids or e["outgoing_id"] in ids]
    return {"venue":context.get("venues",{}).get(venue_key(venue or "")),
            "matchups":pairs,"observed_impact_event_count":len(impact),
            "impact_events":impact,"impact_activation_model_applied":False,
            "status":"HISTORICAL_CONTEXT_NOT_CALIBRATED"}
