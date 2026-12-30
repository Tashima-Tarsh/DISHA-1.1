"""Opt-in authenticated BBL research forecast using the frozen evaluated prior."""
from collections import Counter,defaultdict
from datetime import date
from functools import lru_cache
import gzip,hashlib,json,re
import numpy as np
from ..ball_simulator import BallByBallGenerativeSimulator, resolve_phase_cohort
from scripts.run_chronological_full_match_pilot import Priors
from scripts.run_bbl_nested_retrospective import FrequencyModel,K
from scripts.evaluate_bbl_fantasy_shrinkage import estimate
from scripts.audit_bbl_joint_backtest import xi_weights

BUCKET="disha11-cricket-data-prod"
KEY="gl_research/bbl/live-priors/v1/prior.json.gz"
SHA256="4b64de0db50d7463b0dc20be7b5080f65cc65f4eb055e9e6ca17b692958e0e3c"

def decode(raw):
    if hashlib.sha256(raw).hexdigest()!=SHA256:
        raise ValueError("Pinned BBL prior checksum mismatch")
    d=json.loads(gzip.decompress(raw))
    if d["schema_version"]!="disha.bbl.live-research-priors.v1" or d["cutoff"]!="2025-12-14" or len(d["training_ids"])!=618:
        raise ValueError("Pinned BBL prior provenance mismatch")
    return d

@lru_cache(maxsize=1)
def _load(s3):
    return decode(s3.get_object(Bucket=BUCKET,Key=KEY)["Body"].read())

def restore(d):
    # Reuse the evaluated simulator protocol; no pickled executable content.
    p=Priors.__new__(Priors);p.fmt="T20"
    p.positions=defaultdict(lambda:np.ones(11),{k:np.array(v,float) for k,v in d["positions"].items()})
    for k in ("balls","appearances","catches","stumps"):setattr(p,k,Counter(d[k]))
    p.dismissals=defaultdict(Counter,{k:Counter(v) for k,v in d["dismissals"].items()})
    p.frequency=FrequencyModel([])
    for k in ("base","batter","bowler"):
        setattr(p.frequency,k,defaultdict(lambda:np.zeros(K),{tuple(x):np.asarray(v,float) for x,v in d[k]}))
    return p

def forecast(d,request):
    required={"match_id","match_date","source","team_a","team_b","simulations","seed","research_only"}
    if not isinstance(request,dict) or set(request)-{"save","new_player_names"}!=required or request["research_only"] is not True:
        raise ValueError("Exact BBL forecast inputs and research_only=true required")
    if "save" in request and type(request["save"]) is not bool:raise ValueError("save must be boolean")
    if not isinstance(request["match_id"],str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}",request["match_id"]):
        raise ValueError("Invalid match ID")
    if not isinstance(request["source"],str) or not 1<=len(request["source"].strip())<=1000:
        raise ValueError("Explicit XI and toss source required")
    day=date.fromisoformat(request["match_date"])
    if day<=date.fromisoformat(d["cutoff"]):raise ValueError("Match must follow frozen prior cutoff")
    n=request["simulations"];seed=request["seed"]
    if type(n) is not int or not 8<=n<=64 or type(seed) is not int or not 0<=seed<2**32:
        raise ValueError("Use 8-64 simulations and a 32-bit seed")
    a,b=request["team_a"],request["team_b"]
    if not isinstance(a,list) or not isinstance(b,list) or len(a)!=11 or len(b)!=11 or any(not isinstance(x,str) for x in a+b) or len(set(a+b))!=22:
        raise ValueError("Two distinct XI arrays of canonical player IDs required; team_a bats first")
    missing=sorted(set(a+b)-set(d["names"]))
    new_names=request.get("new_player_names",{})
    if not isinstance(new_names,dict) or set(new_names)!=set(missing) or any(not re.fullmatch(r"[a-f0-9]{8}",pid) or not isinstance(name,str) or not 1<=len(name.strip())<=120 for pid,name in new_names.items()):
        raise ValueError("Explicit names for exactly the unseen canonical player IDs required: "+",".join(missing))
    names={**{pid:aliases[0] for pid,aliases in d["names"].items()},**new_names}
    p=restore(d)
    xa,aa,ka,oa=p.prepare(a);xb,ab,kb,ob=p.prepare(b)
    def model(*,phase,free_hit,batter_id,bowler_id,**kw):
        return p.frequency.predict(phase,free_hit,batter_id,bowler_id,d["alpha"])
    sim=BallByBallGenerativeSimulator(seed=seed,delivery_model=model,match_format="T20",
        dismissal_model=p,fielding_model=p.fielding(np.random.default_rng(seed+1)),wicketkeeper=ka)
    audited=[0]
    def audit(row):
        if not all(t.get("ledger_verified") for t in row["innings"]):raise RuntimeError("Ledger failed")
        audited[0]+=1
    r=sim.simulate_match_samples(xa,xb,n_sims=n,bowling_attack_a=aa,bowling_attack_b=ab,
        opportunities={"A":oa,"B":ob},wicketkeeper_b=kb,fielding_xi_a=a,fielding_xi_b=b,ledger_sink=audit)
    if audited[0]!=n:raise RuntimeError("Incomplete trajectory audit")
    x=r["samples"];ids=r["player_ids"]
    mu,med=estimate(x,ids,d["player_points"],d["population_points"])
    # Translate every raw sample by its mean correction. This preserves the
    # scenario covariance, but is NOT a calibrated predictive distribution.
    shifted=x+mu-x.mean(axis=0)
    players=[{"id":pid,"name":names[pid],"side":"A" if pid in a else "B",
        "mean":float(mu[j]),"median_point_estimate":float(med[j]),"raw_mean":float(x[:,j].mean()),
        "quantiles":np.quantile(shifted[:,j],[.1,.5,.9]).tolist(),
        "variance":float(np.var(shifted[:,j],ddof=1))} for j,pid in enumerate(ids)]
    w=xi_weights(mu)
    return {"status":"LIVE_RESEARCH_FORECAST_NOT_CERTIFIED","research_only":True,"live_xi_verified":False,
        "full_fantasy_calibrated":False,"rank_probability":None,"contest_field_status":"UNCALIBRATED",
        "match_id":request["match_id"],"match_date":day.isoformat(),"source":request["source"],
        "prior_cutoff":d["cutoff"],"prior_sha256":SHA256,"prior_scoring_matches":d["prior_scoring_matches"],"cold_start_ids":missing,"cold_start_identity_evidence":"CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
        "n_sims":n,"seed":seed,"players":players,"player_ids":ids,"covariance":np.cov(shifted,rowvar=False).tolist(),
        "simulation":{"count":n,"audited_trajectories":audited[0],"coverage":r["coverage"]},
        "mean_based_relaxed_xi":{"players":[pid for pid,v in zip(ids,w) if v>0],
            "captain":ids[int(np.argmax(w))],"vice_captain":ids[int(np.flatnonzero(w==1.5)[0])],
            "role_credit_constraints_verified":False},
        "team_total_means":{side:float(np.mean(r["team_totals"][side])) for side in ("A","B")},
        "limitations":["Caller-supplied batting-first XI; not independently verified","Frozen historical prior from 2025-12-14",
            "All-BAT scoring approximation; shifted joint samples are not calibrated; mean-based relaxed XI is not a legal contest team"]}

def execute(s3,request):return forecast(_load(s3),request)
