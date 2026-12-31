"""One BBL match-day research pipeline; no invented platform or weather evidence."""
from collections import Counter
from datetime import date,datetime
from functools import lru_cache
import gzip,hashlib,json,re
import numpy as np
from .bbl_live_research import _load,restore
from .delivery import OUTCOMES,format_phase
from .models import m20
from .spell_intelligence import SpellPolicy,legal_options,key
from .bbl_gl_joint import optimize_joint
from .scenario_reporting import ScenarioAccumulator
from ..ball_simulator import BallByBallGenerativeSimulator, resolve_phase_cohort
from ..official_scoring import RULE_VERSION,ROLES

BUCKET="disha11-cricket-data-prod"
CONTEXT_KEY="gl_research/bbl/matchday-context/v1/context.json.gz"
CONTEXT_SHA256="480a6972c7017044aa7a68b482b17d44adb27848cd6c63dc57a4300da41c56ab"
# Immutable, point-in-time context releases. Historical replays retain their original
# context; subsequent releases are never used before their fitting/availability date.
CONTEXT_RELEASES=(
    ("2026-12-17",CONTEXT_KEY,CONTEXT_SHA256,"2026-01-26",615),
    ("2026-12-29","gl_research/bbl/matchday-context/v2-2026-12-29/context.json.gz",
     "d39cad2236525e74b9cb50fe3e92b1a903800d947fab4dc52cd16826c892c300","2026-12-21",622),
)
RULE_SOURCE="https://www.cricket.com.au/news/4621378/all-you-need-to-know-for-the-bbl16-season-big-bash-2026-27-guide-broadcast-fixtures-schedule-tickets-squads-team-news-tipping-gaming"
STATS=("runs","balls","fours","sixes","wickets","bowled_lbw","overs","legal_balls","conceded","dots","maidens","catches","stumpings","run_outs_direct","run_outs_indirect")

def context_release(day):
    fixture_day=date.fromisoformat(day)
    eligible=[r for r in CONTEXT_RELEASES if fixture_day>=date.fromisoformat(r[0])
              and fixture_day>date.fromisoformat(r[3])]
    if not eligible:raise ValueError("No point-in-time BBL context available")
    return max(eligible,key=lambda r:r[0])


def decode_context(raw,release=None):
    digest=hashlib.sha256(raw).hexdigest()
    eligible=[r for r in CONTEXT_RELEASES if r[2]==digest]
    if not eligible or (release is not None and release!=eligible[0]):
        raise ValueError("BBL context checksum mismatch")
    release=eligible[0]
    d=json.loads(gzip.decompress(raw))
    if d["schema_version"]!="disha.bbl.matchday-context.v1":raise ValueError("BBL context schema mismatch")
    if (d["fit_cutoff"],d["as_of"],len(d["match_ids"]))!=(release[0],release[3],release[4]):
        raise ValueError("BBL context provenance mismatch")
    return {**d,"verified_sha256":digest,"verified_key":release[1]}


@lru_cache(maxsize=4)
def _load_context(s3,release):
    return decode_context(s3.get_object(Bucket=BUCKET,Key=release[1])["Body"].read(),release)


def load_context(s3,day):
    return _load_context(s3,context_release(day))

def validate(request,context):
    required={"fixture","pool","simulations","seed","research_only"}
    optional={"rules","weather","allow_missing_ownership","save","batting_order_mode","contest_simulation","objective"}
    if not isinstance(request,dict) or not required<=set(request) or set(request)-required-optional or request["research_only"] is not True:
        raise ValueError("Explicit BBL research fixture, pool, simulations and seed required")
    if request.get("batting_order_mode","historical") not in ("historical","listed"):
        raise ValueError("Batting order mode must be historical or listed")
    for k in ("allow_missing_ownership","save"):
        if k in request and type(request[k])!=bool:raise ValueError("Boolean "+k+" required")
    f=request["fixture"];required={"match_id","match_date","venue","source","teams","batting_first","scoring_source","scoring_rule_version","appearance_ids"}
    if not isinstance(f,dict) or set(f)!=required or f["scoring_rule_version"]!=RULE_VERSION:raise ValueError("Exact fixture and dated scoring profile required")
    if not isinstance(f["match_id"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",f["match_id"]):raise ValueError("Invalid fixture ID")
    day=date.fromisoformat(f["match_date"])
    if context.get("verified_sha256") and context["verified_sha256"]!=context_release(f["match_date"])[2]:
        raise ValueError("BBL context is not the selected point-in-time release")
    if "contest_simulation" in request:
        from .generated_contest import config
        field=request["contest_simulation"]
        config(field)
        if "rules" not in request or field.get("hero11_match_date", f["match_date"]) != f["match_date"]:
            raise ValueError("Provide contest rules and match the simulation date to the fixture")
    elif "objective" in request:
        raise ValueError("Rank objective requires contest_simulation")
    if day<=date.fromisoformat(context["as_of"]) or day<date.fromisoformat(context["fit_cutoff"]):
        raise ValueError("Fixture must follow context availability and fitting cutoff")
    for k in ("source","scoring_source","venue"):
        if not isinstance(f[k],str) or not 1<=len(f[k].strip())<=1000:raise ValueError("Explicit "+k+" required")
    venue=f["venue"].strip().casefold()
    if venue not in context["venue_matches"]:raise ValueError("Use an exact historical venue key; no silent venue fallback")
    teams=f["teams"]
    if set(teams)!={"A","B"} or f["batting_first"] not in teams:raise ValueError("Two teams and confirmed batting first required")
    all_ids=[];bat_ids={};field_ids={};cold=[]
    for side,t in teams.items():
        if set(t)!={"batting_xi","designated_batter","designated_fielder","keeper","bowling_candidates"}:raise ValueError("Exact team and designated-player inputs required")
        bat=t["batting_xi"];db=t["designated_batter"];df=t["designated_fielder"]
        if not isinstance(bat,list) or len(bat)!=11 or len(set(bat))!=11 or any(not isinstance(p,str) or not re.fullmatch(r"[a-f0-9]{8}",p) for p in bat):raise ValueError("Eleven canonical batting IDs required")
        if (db is None)!=(df is None):raise ValueError("Designated batter and fielder must be paired")
        field=list(bat)
        if db is not None:
            if db not in bat or df in bat or not isinstance(df,str) or not re.fullmatch(r"[a-f0-9]{8}",df):raise ValueError("Invalid designated batter/fielder")
            field=[p for p in bat if p!=db]+[df]
        bowl=t["bowling_candidates"]
        if t["keeper"] not in field or not isinstance(bowl,list) or not 5<=len(bowl)<=11 or len(set(bowl))!=len(bowl) or not set(bowl)<=set(field):
            raise ValueError("Keeper and at least five legal fielding-side bowlers required")
        if t["keeper"] in bowl:raise ValueError("Keeper cannot be an active bowling candidate in this policy")
        if df in bowl:raise ValueError("Designated fielder cannot be an active bowling candidate")
        cold.extend(p for p in bowl if context["spell_players"].get(p,{}).get("total",0)<=0)
        bat_ids[side]=bat;field_ids[side]=field;all_ids.extend(bat+([df] if df else []))
    if len(set(all_ids))!=len(all_ids):raise ValueError("Team identities overlap")
    appear=f["appearance_ids"]
    if not isinstance(appear,list) or len(set(appear))!=len(appear) or not set(appear)<=set(all_ids):
        raise ValueError("Explicit appearance-bonus player IDs required")
    pool=request["pool"]
    if not isinstance(pool,list) or len(pool)!=len(all_ids) or {p.get("id") for p in pool}!=set(all_ids):raise ValueError("Pool must exactly match all 22-24 participants")
    by={p["id"]:p for p in pool}
    for side,t in teams.items():
        for pid in set(bat_ids[side])|set(field_ids[side]):
            p=by[pid]
            if p.get("role") not in ROLES or p.get("side")!=side or not isinstance(p.get("name"),str) or not p["name"].strip() or not isinstance(p.get("source"),str) or not p["source"].strip():
                raise ValueError("Explicit platform role, side, identity and source required")
    n=request["simulations"];seed=request["seed"]
    if type(n)!=int or not 24<=n<=300000 or type(seed)!=int or not 0<=seed<2**32:raise ValueError("24-300000 trajectories and 32-bit seed required")
    weather=request.get("weather")
    if weather is not None:
        required={"source","observed_at","temperature_c","relative_humidity_pct","wind_kmh","precipitation_mm"}
        if not isinstance(weather,dict) or set(weather)!=required or not isinstance(weather["source"],str) or not weather["source"].strip():raise ValueError("Sourced timestamped weather observation required")
        ts=datetime.fromisoformat(weather["observed_at"].replace("Z","+00:00"))
        if ts.tzinfo is None or ts.date()>day:raise ValueError("Weather timestamp must be timezone-aware and no later than fixture date")
        from .lineup_research import numeric
        for k,lo,hi in (("temperature_c",-60,65),("relative_humidity_pct",0,100),("wind_kmh",0,250),("precipitation_mm",0,1000)):
            numeric(weather[k],k,lo,hi)
    return f,all_ids,by,bat_ids,field_ids,venue,cold

class DynamicSpell(SpellPolicy):
    def __init__(self,context):
        p=context["spell_players"];self.players=p;self.overs=20
        self.data={"format":"T20"}
        totals=Counter()
        for v in p.values():totals.update(v["phase"])
        self.pop={k:(totals[k]+1)/(sum(totals.values())+3) for k in ("POWERPLAY","MIDDLE","DEATH")}
        self.surge_start=None
    def probs(self,ids,used,last,over,wickets,last_over):
        options=legal_options(ids,used,last,over,self.overs)
        if not options:raise ValueError("No legal dynamic bowling continuation")
        phase=format_phase(over,"T20")
        weights=[]
        for pid in options:
            p=self.players.get(pid,{})
            total=p.get("total",0)
            if total:
                pp=(p["phase"].get(phase,0)+3*self.pop[phase])/(total+3)
                count=p["state"].get(key(phase,wickets,over-last_over.get(pid,-999)),0)
                conditional=(count+4*pp)/(p["phase"].get(phase,0)+4)
                weight=(total/max(1,p["appearances"]))*pp*conditional
                if over<2:weight*= (p["opening"]+1)/(total+2)
            else:
                # Caller explicitly includes a cold-start bowling candidate;
                # population workload fallback, never fabricated player history.
                weight=2.*self.pop[phase]**2
                if over<2:weight*=.1
            weights.append(weight)
        w=np.asarray(weights);return options,w/w.sum()

class ContextModel:
    def __init__(self,prior,context,venue,rng):
        self.prior=prior;self.context=context;self.venue=venue;self.rng=rng
        self.tables={k:{tuple(key):np.asarray(v,float) for key,v in context[k]} for k in ("actual","generic","venue","pair")}
        self.ratio_cache={}
        self.zero=np.zeros(len(OUTCOMES));self.cache={};self.start=None;self.last=-1
    def reset(self):self.start=None;self.last=-1
    def phase(self,over,wickets):
        if over!=self.last:
            self.last=over
            if self.start is None and 10<=over<=18:
                n,k=self.context["surge_risk"].get(f"{over}|{min(3,wickets//3)}",[0,0])
                total=sum(v[0] for key,v in self.context["surge_risk"].items() if key.split("|")[0]==str(over))
                events=sum(v[1] for key,v in self.context["surge_risk"].items() if key.split("|")[0]==str(over))
                pooled=(events+1)/(total+2);hazard=(k+10*pooled)/(n+10)
                if over==18 or self.rng.random()<hazard:self.start=over
        return "POWERPLAY" if over<4 or (self.start is not None and self.start<=over<self.start+2) else ("DEATH" if over>=15 else "MIDDLE")
    def __call__(self,*,batter_id,bowler_id,legal_balls,wickets,free_hit,**kw):
        ph=self.phase(legal_balls//6,wickets);h=int(free_hit);key=(batter_id,bowler_id,ph,h)
        if key not in self.cache:
            base=self.prior.frequency.predict(ph,bool(h),batter_id,bowler_id,self.context["alpha"]).copy()
            if (ph,h) not in self.ratio_cache:
                a=self.tables["actual"].get((ph,h),self.zero)+.5
                g=self.tables["generic"].get((ph,h),self.zero)+.5
                a=a/a.sum();g=g/g.sum()
                v=self.tables["venue"].get((self.venue,ph,h),self.zero)
                self.ratio_cache[(ph,h)]=((a/g)*((v+5000*a)/(v.sum()+5000))/a)
            base*=self.ratio_cache[(ph,h)];base/=base.sum()
            c=self.tables["pair"].get(key,self.zero)
            base=(120*base+c)/(120+c.sum())
            if free_hit:base[OUTCOMES.index("WICKET")]=0
            base/=base.sum();self.cache[key]=base
        return self.cache[key]

def resolve_batting_order(order,context,rng,mode):
    """Use caller-listed order only when explicitly requested; otherwise retain the historical policy."""
    if mode=="listed":return list(order)
    if mode!="historical":raise ValueError("Batting order mode must be historical or listed")
    logits=np.log(np.asarray([context["batting_positions"].get(pid,[1]*11) for pid in order],float))
    return [order[j] for j in m20(logits,rng)]

def simulate_batch(prior_data,context,request,n,seed):
    f,ids,by,bats,fields,venue,cold=validate(request,context)
    context={**context,"alpha":prior_data["alpha"]}
    p=restore(prior_data);rng=np.random.default_rng(seed+123);model=ContextModel(p,context,venue,rng)
    spell=DynamicSpell(context)
    sim=BallByBallGenerativeSimulator(seed=seed,delivery_model=model,match_format="T20",venue=f["venue"],cohort=resolve_phase_cohort("male","T20","Big Bash League"),
        spell_policy=spell,dismissal_model=p,fielding_model=p.fielding(np.random.default_rng(seed+1)))
    first=f["batting_first"];second="B" if first=="A" else "A";teams=f["teams"]
    points=np.empty((n,len(ids)));totals=np.empty((n,4));early=np.empty((n,2,3))
    opp=np.zeros((len(ids),5));surges=Counter();wins=Counter();audited=0
    opening_pairs={"A":Counter(),"B":Counter()}
    scenarios=ScenarioAccumulator()
    from .player_styles import apply_styles
    def inning(bat,field,target):
        model.reset()
        order=resolve_batting_order(bats[bat],context,rng,request.get("batting_order_mode","historical"))
        opening_pairs[bat]["|".join(sorted(order[:2]))]+=1
        attack=teams[field]["bowling_candidates"];t={"deliveries":[]}
        c=sim.simulate_innings(apply_styles([{"id":pid,"role":by[pid]["role"]} for pid in order]),
            apply_styles([{"id":pid,"role":by[pid]["role"]} for pid in attack]),target=target,trace=t,
            fielding_xi=fields[field],wicketkeeper_override=teams[field]["keeper"])
        if not t.get("ledger_verified"):raise RuntimeError("BBL innings ledger audit failed")
        ev=t["deliveries"];e=next((r for r in ev if r["legal_after"]==60),ev[-1])
        return c,t,[e["runs_after"],e["wickets_after"],e["legal_after"]],model.start
    for j in range(n):
        c,t,e,s=inning(first,second,None);c2,t2,e2,s2=inning(second,first,t["runs"]+1)
        scenarios.add(t["deliveries"],innings="first")
        scenarios.add(t2["deliveries"],target=t["runs"]+1,innings="second")
        audited+=2;totals[j]=[t["runs"],t2["runs"],t["wickets"],t2["wickets"]];early[j]=[e,e2]
        wins[first if t["runs"]>t2["runs"] else second if t["runs"]<t2["runs"] else "TIE"]+=1
        surges[str(s+1) if s is not None else "NOT_TAKEN"]+=1;surges[str(s2+1) if s2 is not None else "NOT_TAKEN"]+=1
        for k,pid in enumerate(ids):
            a=c.get(pid,{});b=c2.get(pid,{})
            st={v:a.get(v,0)+b.get(v,0) for v in STATS}
            st["out"]=a.get("out",False) or b.get("out",False);st["role"]=by[pid]["role"]
            points[j,k]=sim.compute_fantasy_points(st,is_xi=pid in f["appearance_ids"])
            opp[k]+=np.array([st["balls"],st["legal_balls"],st["runs"],st["wickets"],st["catches"]+st["stumpings"]])
    return {"samples":points,"totals":totals,"early":early,"opp_sum":opp,"surges":dict(surges),"wins":dict(wins),"audited_innings":audited,"seed":seed,"player_ids":ids,"opening_pairs":{side:dict(counts) for side,counts in opening_pairs.items()},"scenario_intelligence":scenarios.to_dict()}

def contest_credit_policy(rules):
    """Explicit match rules must not be constrained by the legacy BBL credit policy."""
    if not isinstance(rules,dict):raise ValueError("Explicit sourced contest rules required")
    return "EXPLICIT" if any(k in rules for k in ("captain_multiplier","vice_multiplier","min_credits","max_credits")) else "BBL_LEGACY"

def summarize(prior_data,context,request,batches,*,include_samples=False):
    f,ids,by,bats,fields,venue,cold=validate(request,context)
    if not batches or any(b["player_ids"]!=ids or b["audited_innings"]!=2*len(b["samples"]) for b in batches):raise ValueError("Inconsistent batch identity or ledger")
    if len(set(b["seed"] for b in batches))!=len(batches):raise ValueError("Duplicate batch seeds")
    x=np.concatenate([b["samples"] for b in batches]);n=len(x)
    if n!=request["simulations"]:raise ValueError("Incomplete requested trajectories")
    totals=np.concatenate([b["totals"] for b in batches]);early=np.concatenate([b["early"] for b in batches])
    opp=sum((b["opp_sum"] for b in batches))/n;surges=Counter();wins=Counter()
    for b in batches:surges.update(b["surges"]);wins.update(b["wins"])
    # Current role-specific prior, not the old all-BAT approximation.
    designated={p for t in f["teams"].values() for p in (t["designated_batter"],t["designated_fielder"]) if p is not None}
    mu=x.mean(0);med=np.median(x,axis=0)
    for j,pid in enumerate(ids):
        if pid in designated or pid not in f["appearance_ids"]:continue
        prior=context["role_priors"][by[pid]["role"]]
        row=prior["players"].get(pid,prior["population"])
        mu[j]=.5*mu[j]+.5*row[0];med[j]=.5*med[j]+.5*row[1]
    shifted=x+mu-x.mean(0)
    players=[]
    for j,pid in enumerate(ids):
        col=shifted[:,j]
        players.append({"id":pid,"name":by[pid]["name"],"side":by[pid]["side"],"role":by[pid]["role"],
            "mean":float(mu[j]),"raw_mean":float(x[:,j].mean()),"median_point_estimate":float(med[j]),
            "quantiles":np.quantile(col,[.1,.5,.9]).tolist(),"p95":float(np.quantile(col,.95)),
            "p99":float(np.quantile(col,.99)),"mcse":float(x[:,j].std(ddof=1)/np.sqrt(n)),
            "opportunity":dict(zip(("balls_faced","legal_balls_bowled","runs","wickets","catch_stump"),opp[j].tolist())),
            "designated":pid in designated,"prior_scope":"RAW_ROLE_ONLY" if pid in designated else "ROLE_SENSITIVE_SHRINKAGE_EXPLORATORY"})
    # Correlation is undefined whenever either player's scores are constant.
    covariance=np.cov(shifted,rowvar=False)
    scales=np.sqrt(np.maximum(np.diag(covariance),0))
    denominator=np.outer(scales,scales)
    correlation=np.full_like(covariance,np.nan)
    np.divide(covariance,denominator,out=correlation,where=denominator>0)
    correlation=np.clip(correlation,-1,1)
    correlation_json=[[float(v) if np.isfinite(v) else None for v in row] for row in correlation]
    order=[f["batting_first"],"B" if f["batting_first"]=="A" else "A"]
    scenario_batches=[b.get("scenario_intelligence") for b in batches]
    if all(scenario_batches):
        scenario_summary=ScenarioAccumulator()
        for scenario in scenario_batches:
            scenario_summary.extend(ScenarioAccumulator.from_dict(scenario))
        scenario_report=scenario_summary.to_dict()
        scenario_report["batch_digests"]=[scenario["scenario_digest"] for scenario in scenario_batches]
    else:
        scenario_report=ScenarioAccumulator().to_dict()
    report={"status":"BBL_UNIFIED_RESEARCH_NOT_CERTIFIED","match_id":f["match_id"],"match_date":f["match_date"],"fixture_source":f["source"],
        "research_only":True,"format":"T20","competition":"Big Bash League","audited_innings":2*n,"full_fantasy_calibrated":False,"live_xi_verified":False,"rank_probability":None,"promotion":False,
        "players":players,"player_ids":ids,"n_sims":n,"covariance":covariance.tolist(),
        "correlation":correlation_json,
        "simulation":{"count":n,"audited_innings":2*n,"seeds":[b["seed"] for b in batches],"convergence_half_max_mean_delta":float(np.max(abs(x[:n//2].mean(0)-x[n//2:].mean(0))))},
        "innings_order":order,"batting_order":{"mode":request.get("batting_order_mode","historical"),"listed_order_verified":False},"team_total_wicket_quantiles":np.quantile(totals,[.1,.5,.9],axis=0).tolist(),
        "first_60_legal_balls_mean":dict(zip(order,early.mean(0).tolist())),"wins":dict(wins),"surge_start_over_counts":dict(surges),
        "scenario_intelligence":scenario_report,
        "context":{"sha256":context.get("verified_sha256"),"key":context.get("verified_key"),"fit_cutoff":context.get("fit_cutoff"),"as_of":context["as_of"],"matches":len(context["match_ids"]),"venue_matches":context["venue_matches"][venue],
            "role_scoring_matches":context["role_scoring_matches"],"observed_surge_windows":context["power_surge_windows"],"cold_start_bowlers":cold,"delivery_prior_cutoff":prior_data["cutoff"]},
        "weather":{"evidence":request.get("weather"),"numerically_applied":False,"status":"NO_HISTORICAL_WEATHER_CALIBRATION_ARTIFACT"},
        "scoring":{"rule_version":RULE_VERSION,"source":f["scoring_source"],"appearance_ids":f["appearance_ids"],"status":"CALLER_ATTESTED_PROFILE_PARTIAL_EVENT_MODEL"},
        "limitations":["Context refit and role-specific blend not independently qualified","Nine-event simulator excludes compound extras and noncredited dismissals","No over-rate timing model","Shifted scenarios are not calibrated predictive intervals","Weather is recorded but no learned weather effect is applied","Bowling choices are probabilistic estimates; historical batting order is sampled, listed order is caller-supplied and not independently verified"]}
    if all(b.get("opening_pairs") for b in batches):
        from .opening_pair_model import summarize_pairs
        pairs={"A":Counter(),"B":Counter()}
        for b in batches:
            for side in pairs:pairs[side].update(b["opening_pairs"][side])
        report["opening_partnership_estimate"]=summarize_pairs(pairs,f["match_date"])
        from .style_matchup_model import fixture_matchups
        report["style_matchup_estimates"]=fixture_matchups(ids,by,f["match_date"])
    if "rules" in request:
        try:report["gl"]=optimize_joint(shifted,ids,request["pool"],request["rules"],bbl=True,allow_missing_ownership=request.get("allow_missing_ownership",False),credit_policy=contest_credit_policy(request["rules"]),
            contest_simulation=request.get("contest_simulation"),objective=request.get("objective","sole_first"))
        except ValueError as e:report["gl"]={"status":"BLOCKED_CONTEST_INPUT_OR_INFEASIBLE","reason":str(e),"constraints_verified":False}
    else:report["gl"]={"status":"NOT_REQUESTED","constraints_verified":False}
    if include_samples:report["joint_samples"]=shifted.tolist()
    return report,shifted

DELIVERY_SHA256="313a8fe82e62df3d8a24638ff80f58756abbac9edbcff86d8e358b0137509c28"
DELIVERY_FROM="2026-12-29"


@lru_cache(maxsize=1)
def _delivery_update():
    from pathlib import Path
    from .bbl_live_research import SHA256
    raw=Path(__file__).with_name("bbl_delivery_delta.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=DELIVERY_SHA256:
        raise ValueError("BBL delivery update checksum mismatch")
    data=json.loads(raw)
    if data["cutoff"]!=DELIVERY_FROM or data["parent_sha256"]!=SHA256:
        raise ValueError("BBL delivery update provenance mismatch")
    return data


def matchday_prior(prior,day):
    """Apply only to later matches. Do not mutate the shared forecast cache."""
    if date.fromisoformat(day)<date.fromisoformat(DELIVERY_FROM):
        return prior
    delta=_delivery_update()
    result={**prior,"cutoff":DELIVERY_FROM,"alpha":delta["alpha"]}
    for name in ("base","batter","bowler"):
        counts={tuple(key):values for key,values in prior[name]}
        for key,extra in delta[name]:
            old=counts.get(tuple(key),[0]*len(OUTCOMES))
            counts[tuple(key)]=[a+b for a,b in zip(old,extra)]
        result[name]=[[list(key),values] for key,values in sorted(counts.items())]
    return result


def execute(s3,request):
    if not isinstance(request,dict) or type(request.get("simulations"))!=int or not 24<=request["simulations"]<=64:raise ValueError("Lambda supports 24-64; use bounded EC2 batch runner for larger jobs")
    d=_load(s3);c=load_context(s3,request["fixture"]["match_date"])
    validate(request,c)
    d=matchday_prior(d,request["fixture"]["match_date"])
    report=summarize(d,c,request,[simulate_batch(d,c,request,request["simulations"],request["seed"])],include_samples=True)[0]
    if d["cutoff"]==DELIVERY_FROM:
        report["context"]["delivery_update_sha256"]=DELIVERY_SHA256
        report["limitations"].append("Delivery counts use Cricsheet through 16 Dec 2026 plus HEA-STR on 28 Dec only. Role, venue and fielding priors use the selected immutable context cutoff.")
    return report
