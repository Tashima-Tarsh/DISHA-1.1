"""Build point-in-time BBL contextual counts and role-specific score priors.

Use only completed scorecards whose match AND publication dates precede cutoff.
Modern Power Surge data is observed from Cricsheet's powerplays, not assumed.
"""
import argparse,gzip,hashlib,json
from collections import Counter,defaultdict
from datetime import date
from pathlib import Path
import zipfile
import numpy as np
from gl_engine.intelligence.delivery import OUTCOMES,classify,format_phase
from gl_engine.intelligence.spell_intelligence import innings_rows,state_counts,key
from gl_engine.historical_replay import replay_match
from gl_engine.complete_events import empty_player,scorecard_fantasy
from gl_engine.official_scoring import ROLES
from scripts.run_chronological_full_match_pilot import digest

def build(archive,cutoff):
    boundary=date.fromisoformat(cutoff)
    k=len(OUTCOMES)
    cnt=lambda:np.zeros(k,dtype=int)
    actual=defaultdict(cnt);generic=defaultdict(cnt);venue=defaultdict(cnt);pair=defaultdict(cnt)
    batting=defaultdict(lambda:np.ones(11));spells={};surge=defaultdict(lambda:[0,0])
    points={r:defaultdict(list) for r in ROLES};pop={r:[] for r in ROLES}
    names=defaultdict(set);matches=[];role_matches=[];venues=Counter();windows=0;latest=""
    with zipfile.ZipFile(archive) as z:
        for fn in sorted(z.namelist()):
            if not fn.endswith(".json"):continue
            d=json.loads(z.read(fn));i=d["info"];created=d.get("meta",{}).get("created")
            if not created or max(max(i["dates"]),created)>=cutoff:continue
            if i.get("event",{}).get("name")!="Big Bash League" or i.get("gender")!="male" or i.get("match_type")!="T20":continue
            if i.get("overs")!=20 or i.get("balls_per_over")!=6 or i.get("outcome",{}).get("method") or i.get("outcome",{}).get("result"):continue
            reg=i["registry"]["people"];mid=Path(fn).stem;matches.append(mid);latest=max(latest,max(max(i["dates"]),created))
            ground=i.get("venue","").strip().casefold()
            if ground:venues[ground]+=1
            for name,pid in reg.items():names[pid].add(name)
            for ids,pid,used,last,o,w,history in innings_rows(d,"T20"):
                if o==0:
                    for member in ids:spells.setdefault(member,state_counts())["appearances"]+=1
                p=spells.setdefault(pid,state_counts());p["total"]+=1
                ph=format_phase(o,"T20");p["phase"][ph]=p["phase"].get(ph,0)+1
                st=key(ph,w,o-history.get(pid,-999));p["state"][st]=p["state"].get(st,0)+1;p["opening"]+=int(o<2)
            for inn in d.get("innings",[]):
                if inn.get("super_over"):continue
                pp=inn.get("powerplays",[]);modern=any(p["type"]=="mandatory" and int(p["from"])==0 and int(p["to"])==3 for p in pp)
                starts=[int(p["from"]) for p in pp if p["type"]=="batting" and 10<=int(p["from"])<=18 and int(p["to"]) in (int(p["from"]),int(p["from"])+1)]
                start=starts[0] if modern and len(starts)==1 else None
                if start is not None:windows+=1
                order=[];wickets=0;hit=False
                for ov in inn["overs"]:
                    o=ov["over"];ds=ov["deliveries"]
                    if modern and 10<=o<=18 and (start is None or o<=start):
                        # A reached over is an observed at-risk decision; stop at actual surge.
                        s=f"{o}|{min(3,wickets//3)}";surge[s][0]+=1;surge[s][1]+=int(o==start)
                    phase="POWERPLAY" if o<4 or (start is not None and start<=o<start+2) else ("DEATH" if o>=15 else "MIDDLE")
                    for ball in ds:
                        bat=reg[ball["batter"]];bowl=reg[ball["bowler"]]
                        for p in (bat,reg[ball["non_striker"]]):
                            if p not in order:order.append(p)
                        y=classify(ball);ex=ball.get("extras",{})
                        if modern and y in OUTCOMES and not (hit and y=="WICKET"):
                            j=OUTCOMES.index(y);h=int(hit)
                            actual[(phase,h)][j]+=1;generic[(format_phase(o,"T20"),h)][j]+=1
                            venue[(ground,phase,h)][j]+=1;pair[(bat,bowl,phase,h)][j]+=1
                        wickets+=sum(w["kind"] not in ("retired hurt","retired not out") for w in ball.get("wickets",[]))
                        hit="noballs" in ex or (hit and "wides" in ex)
                for pos,p in enumerate(order[:11]):batting[p][pos]+=1
            # Reconstruct the same scorecard under each potential platform role.
            # This is role-sensitive research scoring, not historical contest truth.
            ids=[reg[n] for v in i.get("players",{}).values() for n in v]
            if len(ids)!=22 or len(set(ids))!=22:continue
            try:
                r=replay_match(d)
                if r["unsupported_events"] or len(r["innings"])!=2 or set(r["players"])-set(ids):continue
                card={p:r["players"].get(p,empty_player()) for p in ids}
                weight=2**(-(boundary-date.fromisoformat(max(i["dates"]))).days/730.)
                for role in sorted(ROLES):
                    score=scorecard_fantasy(card,participation=dict.fromkeys(ids,True),roles=dict.fromkeys(ids,role))["player_points"]
                    for p,v in score.items():points[role][p].append([v,weight]);pop[role].append([v,weight])
                role_matches.append(mid)
            except (ValueError,KeyError,TypeError):continue
    if not matches or not windows or not role_matches:raise ValueError("Insufficient historical context")
    def table(x):return [[list(k),v.tolist()] for k,v in sorted(x.items())]
    # Compact weighted player mean and median, with fixed five pseudo-appearances.
    from scripts.evaluate_bbl_fantasy_shrinkage import weighted_quantile
    priors={}
    for role in sorted(ROLES):
        pv,pw=np.array(pop[role]).T;mean=float(np.average(pv,weights=pw));median=weighted_quantile(pv,pw,.5)
        rows={}
        for pid,v in points[role].items():
            x,w=np.array(v).T;rows[pid]=[(float(x@w)+5*mean)/(float(w.sum())+5),weighted_quantile(np.append(x,median),np.append(w,5.),.5),len(v)]
        priors[role]={"population":[mean,median],"players":rows}
    return {"schema_version":"disha.bbl.matchday-context.v1","as_of":latest,"fit_cutoff":cutoff,
        "archive_sha256":digest(archive),"match_ids":matches,"role_scoring_matches":len(role_matches),
        "power_surge_windows":windows,"surge_risk":dict(surge),"actual":table(actual),"generic":table(generic),
        "venue":table(venue),"venue_matches":dict(venues),"pair":table(pair),"spell_players":spells,
        "batting_positions":{p:v.tolist() for p,v in batting.items()},"role_priors":priors,
        "names":{p:sorted(v) for p,v in names.items()},"scope":"POINT_IN_TIME_CONTEXT_REFIT_EXPLORATORY_NOT_INDEPENDENT",
        "weather_model":None}

def main():
    p=argparse.ArgumentParser()
    for k in ("archive","cutoff","output"):p.add_argument("--"+k,required=True)
    a=p.parse_args();d=build(a.archive,a.cutoff);raw=gzip.compress(json.dumps(d,sort_keys=True,separators=(",",":"),allow_nan=False).encode(),mtime=0)
    with Path(a.output).open("xb") as f:f.write(raw)
    print(json.dumps({"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"matches":len(d["match_ids"]),"role_scoring_matches":d["role_scoring_matches"],"surge_windows":d["power_surge_windows"],"as_of":d["as_of"],"venues":len(d["venue_matches"]),"matchups":len(d["pair"])}))
if __name__=="__main__":main()
