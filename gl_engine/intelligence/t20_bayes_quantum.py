"""Frozen Bayesian residual calibration and bounded CPU optimization research.

The fit used reconstructed T20 scores from a pre-2025 cohort frequency
simulator, not the active player-model binding. Caller-supplied samples and
platform evidence are not independently authenticated. No rank claims.
"""
from datetime import date
from functools import lru_cache
from itertools import combinations, islice, permutations
from pathlib import Path
import hashlib
import json
import math

import numpy as np
from scipy.stats import t

from gl_engine.intelligence.lineup_research import credit_units, numeric

ROLES = ("WK", "BAT", "AR", "BOWL")
SAMPLE_MODEL = "PRE2025_GENDER_FREQUENCY_ALPHA100_RESEARCH"
ARTIFACT_DIGEST = "d47ea8885eb2b8ca6594d9f256950ae620d3a571223d066c5343ae834a3e1522"
SNAPSHOT = Path(__file__).with_name("t20_bayes_quantum_snapshot.json")
SNAPSHOT_DIGEST = "3eff4f46878f1ec039f198c7e69696638f1f17002f04bf5e7e32d37413005fb9"
RISK = 0.002


@lru_cache(maxsize=1)
def artifact():
    raw = SNAPSHOT.read_bytes()
    if hashlib.sha256(raw).hexdigest() != SNAPSHOT_DIGEST:
        raise RuntimeError("Bayesian snapshot checksum mismatch")
    d = json.loads(raw)
    if (d["schema"] != "disha.t20.bayes_quantum_research.v1"
            or d["artifact_sha256"] != ARTIFACT_DIGEST
            or d["sample_model"] != SAMPLE_MODEL
            or d["research_only"] is not True
            or d["independent_confirmation"] is not False):
        raise RuntimeError("Bayesian snapshot provenance mismatch")
    return d


def evidence():
    return {"status": "BAYESIAN_QUANTUM_RESEARCH_AVAILABLE",
            "sample_model": SAMPLE_MODEL, "source": artifact(),
            "research_only": True, "active_player_model_modified": False,
            "actual_contest_rank_calibrated": False, "rank_probability": None}


def _matrix(values, width, name, lo, hi):
    if (not isinstance(values, list) or len(values) != 40
            or any(not isinstance(row, list) or len(row) != width for row in values)):
        raise ValueError(f"{name} requires exactly 40 by {width} samples")
    for row in values:
        for x in row:
            numeric(x, name, lo, hi)
    return np.asarray(values, dtype=float)


def _predict(samples, keys, states, low=None, high=None):
    raw = samples.mean(axis=0)
    offsets = np.asarray([states[k]["mean"] for k in keys])
    widths = np.asarray([
        t.ppf(.9, 2*states[k]["alpha"]) * math.sqrt(
            states[k]["beta"]*(states[k]["kappa"]+1) /
            (states[k]["alpha"]*states[k]["kappa"]))
        for k in keys])
    mean = raw + offsets
    lo, hi = mean-widths, mean+widths
    if low is not None:
        mean, lo, hi = (np.maximum(v, low) for v in (mean, lo, hi))
    if high is not None:
        mean, lo, hi = (np.minimum(v, high) for v in (mean, lo, hi))
    return [{"raw_mean": float(m), "posterior_mean": float(p),
             "nominal_80_interval": [float(a), float(b)]}
            for m,p,a,b in zip(raw,mean,lo,hi)]


def _rules(rules, pool):
    allowed = {"credit_budget","min_credits","max_credits","exact_credits",
               "max_per_side","role_limits","captain_multiplier","vice_multiplier","source"}
    required = allowed - {"min_credits","max_credits","exact_credits"}
    if not isinstance(rules, dict) or not required <= set(rules) <= allowed:
        raise ValueError("Explicit contest rules required")
    if not isinstance(rules["source"], str) or not rules["source"].strip() or len(rules["source"])>1000:
        raise ValueError("Contest rules source required")
    budget = credit_units(rules["credit_budget"])
    lower = credit_units(rules.get("min_credits",0))
    upper = credit_units(rules.get("max_credits",rules["credit_budget"]))
    if "exact_credits" in rules:
        lower = upper = credit_units(rules["exact_credits"])
    if not 100 <= budget <= 50000 or not 0 <= lower <= upper <= budget:
        raise ValueError("Invalid credit bounds")
    maximum = rules["max_per_side"]
    if type(maximum) is not int or not 6 <= maximum <= 11:
        raise ValueError("Invalid maximum per side")
    cm = numeric(rules["captain_multiplier"],"captain multiplier",1,5)
    vm = numeric(rules["vice_multiplier"],"vice multiplier",1,5)
    if not cm > vm > 1:
        raise ValueError("Distinct captain and vice multipliers required")
    limits = rules["role_limits"]
    if not isinstance(limits,dict) or set(limits)!=set(ROLES):
        raise ValueError("Every role limit required")
    for v in limits.values():
        if not isinstance(v,list) or len(v)!=2 or any(type(x) is not int for x in v) or not 0<=v[0]<=v[1]<=11:
            raise ValueError("Invalid role limits")
    credits=[];sides=[];roles=[]
    for p in pool:
        if set(p)!={"id","prior_role","role","credits","side","source"}:
            raise ValueError("Exact platform player evidence required for optimization")
        if p["role"] not in ROLES or p["side"] not in ("A","B"):
            raise ValueError("Invalid role/side")
        if not isinstance(p["source"],str) or not p["source"].strip() or len(p["source"])>1000:
            raise ValueError("Player evidence source required")
        c=credit_units(p["credits"])
        if not 10<=c<=5000:
            raise ValueError("Invalid player credits")
        credits.append(c);sides.append(p["side"]);roles.append(p["role"])
    if sides.count("A")!=11 or sides.count("B")!=11:
        raise ValueError("Exactly two source-supplied elevens are required")
    return np.array(credits),np.array(sides),np.array(roles),lower,upper,maximum,limits,cm,vm


def _objective(x, mu, cov):
    return float(mu @ x-RISK*(x @ cov @ x))


def _exact_qubo(pool, rules, mu, cov):
    """Exact roster enumeration; C/VC is optimized conditionally on best XI."""
    credits,sides,roles,lo,hi,maximum,limits,cm,vm = _rules(rules,pool)
    it = combinations(range(22),11)
    best=-math.inf; selected=None; legal=0; examined=0
    while True:
        chunk=list(islice(it,8192))
        if not chunk:
            break
        idx=np.asarray(chunk,dtype=np.intp); examined+=len(idx)
        totals=credits[idx].sum(axis=1)
        ok=(totals>=lo)&(totals<=hi)
        for side in ("A","B"):
            ok&=(sides[idx]==side).sum(axis=1)<=maximum
        for role in ROLES:
            n=(roles[idx]==role).sum(axis=1);a,b=limits[role]
            ok&=(n>=a)&(n<=b)
        idx=idx[ok];legal+=len(idx)
        if not len(idx):
            continue
        score=mu[idx].sum(axis=1)-RISK*cov[idx[:,:,None],idx[:,None,:]].sum(axis=(1,2))
        j=int(np.argmax(score))
        if score[j]>best:
            best=float(score[j]);selected=idx[j].copy()
    if selected is None:
        raise ValueError("No legal XI under supplied rules")
    x=np.zeros(22);x[selected]=1
    cvc=(-math.inf,None,None)
    for c,v in permutations(selected,2):
        z=x.copy(); z[c]+=cm-1;z[v]+=vm-1
        val=_objective(z,mu,cov)
        if val>cvc[0]:
            cvc=(val,int(c),int(v))
    return {"status":"EXACT_RESEARCH_ROSTER_OBJECTIVE",
            "player_ids":[pool[i]["id"] for i in selected],
            "captain_id":pool[cvc[1]]["id"],"vice_captain_id":pool[cvc[2]]["id"],
            "credits":float(sum(credits[selected])/100),
            "combinations_examined":examined,"legal_lineups":legal,
            "unmultiplied_qubo_objective":best,"cvc_objective":cvc[0],
            "captain_vice_search":"EXACT_110_CONDITIONAL_ON_SELECTED_XI_NOT_JOINT_GLOBAL_OPTIMUM",
            "objective":"MEAN_MINUS_0.002_VARIANCE_NOT_CONTEST_RANK",
            "platform_evidence":"CALLER_SUPPLIED_UNVERIFIED",
            "rank_probability":None,"guaranteed_rank":False}


def _qaoa_probe(mu,cov):
    """8-qubit exact statevector emulation; reduced diagnostic only, no device."""
    states=np.arange(256)
    bits=((states[:,None]>>np.arange(8))&1).astype(float)
    valid=bits.sum(1)==4
    order=np.argsort(-mu,kind="stable")
    x=np.zeros((256,22))
    x[:,order[:7]]=1; x[:,order[7:15]]=bits
    score=x@mu-RISK*np.einsum("ij,ij->i",x@cov,x)
    penalty=2*(np.ptp(score)+1)
    energy=-score+penalty*(bits.sum(1)-4)**2
    energy=(energy-energy.min())/(np.std(energy)+1e-9)
    best=None
    for gamma in np.linspace(0,2*np.pi,17):
        initial=np.exp(-1j*gamma*energy)/16
        for beta in np.linspace(0,np.pi/2,17):
            psi=initial.copy()
            co=np.cos(beta);si=-1j*np.sin(beta)
            for k in range(8):
                i=states[(states&(1<<k))==0];j=i+(1<<k)
                a=psi[i].copy();b=psi[j].copy()
                psi[i]=co*a+si*b;psi[j]=co*b+si*a
            prob=abs(psi)**2;val=float(prob@energy)
            if best is None or val<best[0]:
                best=(val,prob)
    p=best[1];p/=p.sum()
    opt=valid&np.isclose(score,score[valid].max(),rtol=0,atol=1e-8)
    return {"status":"CPU_STATEVECTOR_REDUCED_DIAGNOSTIC",
            "qubits":8,"depth_p":1,"feasible_combinations":int(valid.sum()),
            "feasible_probability":float(p[valid].sum()),
            "optimal_probability":float(p[opt].sum()),
            "quantum_hardware":False,"platform_constraints_checked":False}


def evaluate(obj):
    required={"gender","match_date","sample_model","research_only","players","player_samples"}
    allowed=required|{"team_totals","wickets","rules","qaoa_probe"}
    if not isinstance(obj,dict) or not required<=set(obj)<=allowed or obj["research_only"] is not True:
        raise ValueError("Exact research-only inputs required")
    if obj["sample_model"]!=SAMPLE_MODEL:
        raise ValueError("Not compatible with the active production player model; explicit research sample binding required")
    if obj["gender"] not in ("male","female"):
        raise ValueError("Explicit gender required")
    if not isinstance(obj["match_date"],str) or date.fromisoformat(obj["match_date"])<date(2026,1,1):
        raise ValueError("Match date precedes frozen fit cutoff")
    if "qaoa_probe" in obj and type(obj["qaoa_probe"]) is not bool:
        raise ValueError("qaoa_probe must be boolean")
    pool=obj["players"]
    if not isinstance(pool,list) or len(pool)!=22:
        raise ValueError("Exactly 22 source-listed players required")
    ids=[];roles=[]
    for p in pool:
        if (not isinstance(p,dict) or not {"id","prior_role"}<=set(p)<={"id","prior_role","role","credits","side","source"}
                or not isinstance(p["id"],str) or not 1<=len(p["id"])<=100
                or p["prior_role"] not in ROLES):
            raise ValueError("Canonical player ID and prior-inferred role required")
        ids.append(p["id"]);roles.append(p["prior_role"])
    if len(set(ids))!=22:
        raise ValueError("Distinct player IDs required")
    samples=_matrix(obj["player_samples"],22,"player_samples",-10000,10000)
    fit=artifact()["bayes"][obj["gender"]]
    predictions=_predict(samples,roles,fit["players"]["states"])
    result={"status":"BAYESIAN_RESEARCH_INFERENCE","research_only":True,
            "artifact_sha256":ARTIFACT_DIGEST,"sample_model":SAMPLE_MODEL,
            "sample_provenance":"CALLER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED",
            "active_player_model_modified":False,"actual_contest_rank_calibrated":False,
            "rank_probability":None,"players":[{"id":pid,**p} for pid,p in zip(ids,predictions)]}
    for key,low,high in (("team_totals",0,2000),("wickets",0,10)):
        if key in obj:
            data=_matrix(obj[key],2,key,low,high)
            result[key]=_predict(data,("innings_1","innings_2"),fit[key]["states"],low,10 if key=="wickets" else None)
    mu=np.array([p["posterior_mean"] for p in predictions])
    cov=np.cov(samples,rowvar=False)
    if "rules" in obj:
        result["optimization"]=_exact_qubo(pool,obj["rules"],mu,cov)
    if obj.get("qaoa_probe",False):
        result["qaoa"]=_qaoa_probe(mu,cov)
    return result
