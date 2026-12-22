"""Chronological T20 simulator calibration research, fixed protocol.
No model selection on test results; no actual contest claims."""
import os,sys,json,hashlib,zipfile,time,math,collections,traceback
from pathlib import Path
import numpy as np
from collections import Counter,defaultdict
from scripts.run_chronological_full_match_pilot import Priors,doc
from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.historical_replay import replay_match
from gl_engine.complete_events import empty_player,scorecard_fantasy
ROOT=Path(os.environ["DISHA_T20_COHORT_DIR"])
OUT=Path(os.environ["DISHA_T20_CALIBRATION_OUTPUT"])
OUT.mkdir(parents=True,exist_ok=True)
REV="e565ac9c0add76c9514c687bb7b45972a2816515"
N=40
FIT="2025-07-01";CAL="2026-01-01";TRAIN="2025-01-01"
# Distinct periods: fit-bias, interval calibration, test. Fixed target per cohort.
LIMIT={"fit":3,"calibration":4,"test":5}
def sha(path):
 h=hashlib.sha256()
 with open(path,'rb') as f:
  for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
 return h.hexdigest()
def stable(s):return int(hashlib.sha256(s.encode()).hexdigest()[:8],16)
def league_map():
 m={}
 for p in ROOT.glob("*.zip"):
  label=p.stem
  if label=="bbl-female":lg="wbbl"
  elif label.removesuffix("-male") in ("bbl","ipl","ilt20","sa20","psl","cpl","bpl","lpl"):lg=label.removesuffix("-male")
  else:continue
  with zipfile.ZipFile(p) as z:
   for n in z.namelist():
    if n.endswith(".json") and Path(n).stem.isdigit():m[Path(n).stem]=lg
 return m
LG=league_map()
def league(mid,i):
 if mid in LG:return LG[mid]
 if "women's premier league" in str(i.get("event",{}).get("name","")).lower():return "wpl"
 return "international" if i.get("team_type")=="international" else "other_domestic"
def valid_shape(d,g):
 i=d["info"];inn=d.get("innings",[])
 if i.get("gender")!=g or i.get("match_type") not in ("T20","IT20") or i.get("overs")!=20 or i.get("balls_per_over")!=6:return "format"
 if i.get("outcome",{}).get("method") or i.get("outcome",{}).get("result") or not i.get("outcome",{}).get("winner"):return "adjusted_or_nonwin"
 if len(inn)!=2 or any(x.get("super_over") or x.get("penalty_runs") for x in inn):return "nonstandard_innings"
 if len(i.get("teams",[]))!=2 or not all(len(i.get("players",{}).get(t,[]))==11 for t in i["teams"]):return "not_two_source_listed_xi"
 if inn[1].get("target",{}).get("overs",20)!=20:return "shortened_target"
 actual=sum(b["runs"]["total"] for over in inn[0]["overs"] for b in over["deliveries"])
 if inn[1].get("target",{}).get("runs",actual+1)!=actual+1:return "adjusted_target"
 return None
def roster(d,prior):
 i=d["info"];reg=i["registry"]["people"];teams=i["teams"];t=i["toss"]
 first=t["winner"] if t["decision"]=="bat" else next(x for x in teams if x!=t["winner"])
 second=next(x for x in teams if x!=first)
 a,b=([reg[p] for p in i["players"][team]] for team in (first,second))
 if len(set(a+b))!=22:raise ValueError("distinct XI identities")
 if i["match_type"]=="IT20":d={**d,"info":{**i,"match_type":"T20"}}
 observed=replay_match(d)
 if observed["unsupported_events"] or len(observed["innings"])!=2:raise ValueError("unsupported replay")
 if [x["team"] for x in observed["innings"]]!=[first,second]:raise ValueError("innings order")
 if set(observed["players"])-set(a+b):raise ValueError("substitute or unknown participant")
 def prep(ids):
  xi,attack,keeper,opp=prior.prepare(ids)
  for p in xi:
   pid=p["id"];pos=float(np.dot(prior.positions[pid],np.arange(1,12))/prior.positions[pid].sum())
   load=prior.balls[pid]/max(1,prior.appearances[pid])
   p["role"]="WK" if pid==keeper else ("AR" if load>=8 and pos<=7 else "BOWL" if load>=8 else "BAT")
  # attack entries are the same player dictionaries as xi.
  return xi,attack,keeper,opp
 xa,aa,ka,oa=prep(a);xb,ab,kb,ob=prep(b)
 roles={p["id"]:p["role"] for p in xa+xb}
 card={pid:observed["players"].get(pid,empty_player()) for pid in a+b}
 points=scorecard_fantasy(card,participation=dict.fromkeys(a+b,True),roles=roles,match_format="T20")["player_points"]
 return (xa,xb,aa,ab,ka,kb,oa,ob,a,b,roles,points,observed,first)
def run_one(d,mid,lg,split,prior,prepared):
 xa,xb,aa,ab,ka,kb,oa,ob,a,b,roles,points,observed,first=prepared
 # Frozen alpha=100 is not selected on test. All delivery and workload priors are from pre-2025 archive.
 def model(*,phase,free_hit,batter_id,bowler_id,**kw):
  return prior.frequency.predict(phase,free_hit,batter_id,bowler_id,100)
 seed=stable(mid)
 sim=BallByBallGenerativeSimulator(seed=seed,delivery_model=model,match_format="T20",
    venue=d["info"].get("venue"),dismissal_model=prior,fielding_model=prior.fielding(np.random.default_rng(seed+1)),wicketkeeper=ka)
 audited=[0]
 def audit(r):
  if not all(t.get("ledger_verified") for t in r["innings"]):raise RuntimeError("ledger failed")
  audited[0]+=1
 r=sim.simulate_match_samples(xa,xb,n_sims=N,bowling_attack_a=aa,bowling_attack_b=ab,opportunities={"A":oa,"B":ob},wicketkeeper_b=kb,
   fielding_xi_a=a,fielding_xi_b=b,ledger_sink=audit)
 if audited[0]!=N:raise RuntimeError("missing ledger audit")
 x=np.asarray(r["samples"]);ids=r["player_ids"]
 if x.shape!=(N,22) or not np.all(np.isfinite(x)):raise RuntimeError("invalid player samples")
 tot=np.stack([r["team_totals"][k] for k in ("A","B")],axis=1)
 wk=np.stack([r["wickets"][k] for k in ("A","B")],axis=1)
 if tot.shape!=(N,2) or wk.shape!=(N,2):raise RuntimeError("invalid team samples")
 return {"match_id":mid,"date":max(d["info"]["dates"]),"league":lg,"split":split,"audited":audited[0],"seed":seed,
 "player_ids":ids,"roles":[roles[p] for p in ids],"team_totals":tot.tolist(),"wickets":wk.tolist(),"players":x.tolist(),
 "actual_team_totals":[z["runs"] for z in observed["innings"]],"actual_wickets":[z["wickets"] for z in observed["innings"]],
 "actual_players":[points[p] for p in ids],"winner":0 if d["info"]["outcome"]["winner"]==first else 1}
def run_gender(g):
 source=ROOT/f"all-t20-{g}.zip"
 rows=[];exclusions=Counter();tr=[];groups=defaultdict(list)
 with zipfile.ZipFile(source) as z:
  for name in z.namelist():
   mid=Path(name).stem
   if not mid.isdigit() or not name.endswith(".json"):continue
   d=json.loads(z.read(name));i=d["info"];day=max(i["dates"]);created=d.get("meta",{}).get("created")
   if day<TRAIN:
    if isinstance(created,str) and max(day,created)<TRAIN and i.get("match_type") in ("T20","IT20") and i.get("gender")==g and i.get("overs")==20 and i.get("balls_per_over")==6 and not i.get("outcome",{}).get("method"):
     tr.append(mid)
    continue
   split="fit" if day<FIT else "calibration" if day<CAL else "test"
   why=valid_shape(d,g)
   if why:exclusions[(split,why)]+=1;continue
   lg=league(mid,i);groups[(split,lg)].append((day,mid))
  print(g,"TRAIN",len(tr),"eligible groups", {str(k):len(v) for k,v in groups.items()},flush=True)
  prior=Priors(z,{"training_ids":tr,"cutoff":TRAIN},"T20")
  print(g,"PRIOR_READY",len(prior.appearances),flush=True)
  with (OUT/(g+"-rows.jsonl")).open("w") as f:
   for (split,lg),matches in sorted(groups.items()):
    # deterministic hash sample, independent of observed score; fallback only for eligibility.
    ordered=sorted(matches,key=lambda v:(stable("fixed-v1:"+v[1]),v[1]))
    valid=0
    for day,mid in ordered:
     if valid>=LIMIT[split]:break
     try:
      d=doc(z,mid);prepared=roster(d,prior)
      r=run_one(d,mid,lg,split,prior,prepared)
      f.write(json.dumps(r,separators=(",",":"))+"\n");f.flush();rows.append(r);valid+=1
      print(g,split,lg,mid,valid,"completed",flush=True)
     except (ValueError,KeyError,RuntimeError,IndexError) as e:exclusions[(split,str(e)[:160])]+=1
    print(g,split,lg,"selected",valid,"eligible",len(matches),flush=True)
 meta={"gender":g,"source_sha256":sha(source),"training_count":len(tr),"training_ids_sha256":hashlib.sha256("\n".join(sorted(tr)).encode()).hexdigest(),"group_source_counts":{f"{k[0]}:{k[1]}":len(v) for k,v in groups.items()},"exclusions":{f"{k[0]}:{k[1]}":v for k,v in exclusions.items()},"simulated_matches":len(rows),"trajectories":sum(v["audited"] for v in rows)}
 (OUT/(g+"-inventory.json")).write_text(json.dumps(meta,indent=2));print(g,"COMPLETE",json.dumps(meta),flush=True)
def array(r,key):return np.asarray(r[key],float)
def summaries(rows,key):
 # shape [matches] of per-match forecasts and target vectors
 ykey="actual_"+key
 out=[]
 for r in rows:
  a=array(r,key);y=array(r,ykey)
  out.append((r,a.mean(axis=0),np.quantile(a,.1,axis=0),np.quantile(a,.9,axis=0),y))
 return out
def quant(a,q=.8):
 if len(a)==0:return 0.
 # finite-sample order statistic, no IID guarantee between players
 z=np.sort(np.asarray(a,float));return float(z[min(len(z)-1,math.ceil((len(z)+1)*q)-1)])
def stats(tuples,offset,width,key):
 obs=[];rawmae=[];newmae=[];rows=[]
 for r,mu,lo,hi,y in tuples:
  off=offset(r);w=width(r)
  cmu=mu+off;clo=lo+off-w;chi=hi+off+w
  if key=="team_totals":
   cmu=np.maximum(cmu,0);clo=np.maximum(clo,0);chi=np.maximum(chi,0)
  if key=="wickets":
   cmu=np.clip(cmu,0,10);clo=np.clip(clo,0,10);chi=np.clip(chi,0,10)
  raw=(y>=lo)&(y<=hi);new=(y>=clo)&(y<=chi)
  rs=(hi-lo)+10*np.maximum(lo-y,0)+10*np.maximum(y-hi,0)
  ns=(chi-clo)+10*np.maximum(clo-y,0)+10*np.maximum(y-chi,0)
  obs.append({"raw_mae":float(abs(mu-y).mean()),"cal_mae":float(abs(cmu-y).mean()),"raw_coverage":float(raw.mean()),"cal_coverage":float(new.mean()),"raw_interval_width":float((hi-lo).mean()),"cal_interval_width":float((chi-clo).mean()),"raw_interval_score":float(rs.mean()),"cal_interval_score":float(ns.mean()),"raw_bias":float((mu-y).mean()),"cal_bias":float((cmu-y).mean())})
  rows.append({"match_id":r["match_id"],"league":r["league"],"date":r["date"],**obs[-1]})
 if not obs:return None
 result={k:float(np.mean([r[k] for r in obs])) for k in obs[0]}
 delta=np.asarray([r["cal_mae"]-r["raw_mae"] for r in obs]);rng=np.random.default_rng(20261221)
 boot=delta[rng.integers(0,len(delta),(2000,len(delta)))].mean(axis=1)
 result["mae_delta_ci95"]=np.quantile(boot,[.025,.975]).tolist();result["matches"]=len(obs);result["targets"]=len(obs)*(22 if key=="players" else 2)
 return {"metrics":result,"rows":rows}
def calibrate(rows,key):
 fit=summaries([r for r in rows if r["split"]=="fit"],key)
 cal=summaries([r for r in rows if r["split"]=="calibration"],key)
 test=summaries([r for r in rows if r["split"]=="test"],key)
 if not fit or not cal or not test:return {"status":"INSUFFICIENT_SPLIT_EVIDENCE","n":[len(fit),len(cal),len(test)]}
 if key=="players":
  by=defaultdict(list)
  for r,m,lo,hi,y in fit:
   for role,v in zip(r["roles"],y-m):by[role].append(float(v))
  pool=[x for v in by.values() for x in v];prior=float(np.mean(pool))
  biases={k:float((sum(v)+20*prior)/(len(v)+20)) for k,v in by.items()}
  off=lambda r:np.asarray([biases.get(k,prior) for k in r["roles"]])
  scores=defaultdict(list)
  for r,m,lo,hi,y in cal:
   o=off(r)
   for role,v in zip(r["roles"],np.maximum.reduce([lo+o-y,y-hi-o,np.zeros(len(y))])):scores[role].append(float(v))
  common=quant([x for v in scores.values() for x in v])
  widths={k:quant(v) if len(v)>=20 else common for k,v in scores.items()}
  wid=lambda r:np.asarray([widths.get(k,common) for k in r["roles"]])
  coeff={"bias_by_role":biases,"pooled_bias":prior,"interval_expansion_by_role":widths,"pooled_expansion":common,"role_cal_counts":{k:len(v) for k,v in scores.items()}}
 else:
  bias=np.mean([y-m for r,m,lo,hi,y in fit],axis=0)
  # Conservative pooled marginal interval correction, calibrated independently of mean fit.
  scores=np.concatenate([np.maximum.reduce([lo+bias-y,y-hi-bias,np.zeros(len(y))]) for r,m,lo,hi,y in cal])
  w=quant(scores);off=lambda r:bias;wid=lambda r:w
  coeff={"bias_by_innings":bias.tolist(),"interval_expansion":w}
 return {"status":"CHRONOLOGICALLY_EVALUATED_RESEARCH","fit_matches":len(fit),"calibration_matches":len(cal),"test_matches":len(test),
 "parameters":coeff,"test":stats(test,off,wid,key),"league_test":{lg:stats([v for v in test if v[0]["league"]==lg],off,wid,key)["metrics"] for lg in sorted({v[0]["league"] for v in test})}}
def win_eval(rows):
 fit=[r for r in rows if r["split"]=="fit"];test=[r for r in rows if r["split"]=="test"]
 if not fit or not test:return None
 def p(r):
  t=array(r,"team_totals");return (np.asarray([(t[:,0]>t[:,1]).sum(),(t[:,0]<t[:,1]).sum(),(t[:,0]==t[:,1]).sum()])+1)/(len(t)+3)
 def adj(p,t):
  q=p**(1/t);return q/q.sum()
 temps=(.75,1.,1.5,2.,3.)
 temp=min(temps,key=lambda t:np.mean([-np.log(adj(p(r),t)[r["winner"]]) for r in fit]))
 def metric(f):
  return {"log_loss":float(np.mean([-np.log(f(p(r))[r["winner"]]) for r in test])),
  "brier":float(np.mean([np.square(f(p(r))-np.eye(3)[r["winner"]]).sum() for r in test]))}
 return {"temperature":temp,"fit_matches":len(fit),"test_matches":len(test),"raw":metric(lambda q:q),"calibrated":metric(lambda q:adj(q,temp))}
def summarize():
 report={"status":"CHRONOLOGICAL_SIMULATOR_AND_PLAYER_RESEARCH_EVALUATION","revision":REV,"protocol":"fixed pre-2025 priors, Jan-Jun 2025 mean fit, Jul-Dec 2025 interval calibration, 2026 temporal test; deterministic hash samples","trajectories_per_match":N,"scoring":"Current repository fantasy scoring reconstructed from raw events with prior-inferred roles, indirect run-out proxy; not platform fantasy scores","model":"Existing DISHA BallByBallGenerativeSimulator with frozen pooled gender frequency model, alpha=100, prior-only batting/bowling/fielding","not_live_model_binding":True,"promotion":False,"actual_contest_rank_calibration":"NO_QUALIFYING_EVIDENCE","results":{}}
 for g in ("male","female"):
  rows=[json.loads(l) for l in (OUT/(g+"-rows.jsonl")).read_text().splitlines()]
  assert len({r["match_id"] for r in rows})==len(rows)
  metas=json.loads((OUT/(g+"-inventory.json")).read_text())
  result={"inventory":metas,"match_counts":dict(Counter(r["split"] for r in rows)),"team_totals":calibrate(rows,"team_totals"),"wickets":calibrate(rows,"wickets"),"players":calibrate(rows,"players"),"winner":win_eval(rows)}
  report["results"][g]=result
  print("SUMMARY",g,json.dumps({k:{**v,"test":v.get("test",{}).get("metrics") if v.get("test") else None,"league_test":{}} if isinstance(v,dict) and k in ("team_totals","wickets","players") else v for k,v in result.items() if k!="inventory"},separators=(",",":")),flush=True)
 (OUT/"manifest.json").write_text(json.dumps(report,indent=2,allow_nan=False))
 print("COMPLETE",flush=True)
if __name__=="__main__":
 if sys.argv[1]=="summary":summarize()
 else:run_gender(sys.argv[1])
