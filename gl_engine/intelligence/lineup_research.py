"""Evidence-bound fantasy research lineup solver (SciPy HiGHS MILP).
No default player attributes, rules, ownership or calibrated rank probabilities.
"""
import math
from decimal import Decimal, InvalidOperation
from scipy.optimize import milp, Bounds, LinearConstraint
import numpy as np

ROLES=("WK","BAT","AR","BOWL")


def credit_units(value, name="credit"):
    if isinstance(value, bool):
        raise ValueError("Invalid " + name)
    try:
        amount = Decimal(str(value))
        units = amount * 100
        if amount < 0 or amount > 500 or not amount.is_finite():
            raise ValueError("Invalid credit")
        if units != units.to_integral_value():
            raise ValueError("Credits must have at most two decimal places")
        return int(units)
    except InvalidOperation as exc:
        raise ValueError("Invalid " + name) from exc


def numeric(v, name, lo, hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("Invalid "+name)
    return float(v)

def optimize(report, pool, rules, mode, ownership_weight):
    if mode not in ("GL","SL"): raise ValueError("Invalid mode")
    if not isinstance(pool,list) or len(pool)!=22 or not isinstance(rules,dict):
        raise ValueError("Exactly 22 confirmed players and explicit contest rules required")
    if set(rules) - {"credit_budget","max_per_side","role_limits","captain_multiplier","vice_multiplier","source","min_credits","max_credits","exact_credits"}:
        raise ValueError("Exact contest rules required")
    if not isinstance(rules["source"],str) or not rules["source"].strip() or len(rules["source"])>1000:
        raise ValueError("Contest rule source required")
    cap=numeric(rules["credit_budget"],"credit budget",1,500)
    min_credits = credit_units(rules.get("min_credits", 0), "minimum credits")
    max_credits = credit_units(rules.get("max_credits", rules["credit_budget"]), "maximum credits")
    if "exact_credits" in rules:
        exact = credit_units(rules["exact_credits"], "exact credits")
        min_credits = max_credits = exact
    if min_credits > max_credits:
        raise ValueError("Minimum credits exceed maximum credits")
    if max_credits > credit_units(cap):
        raise ValueError("Credit constraint exceeds total credit budget")

    maximum=numeric(rules["max_per_side"],"team maximum",6,11)
    if maximum!=int(maximum): raise ValueError("Integer team maximum required")
    cm=numeric(rules["captain_multiplier"],"captain multiplier",1,5)
    vm=numeric(rules["vice_multiplier"],"vice captain multiplier",1,cm)
    if cm<=vm: raise ValueError("Captain multiplier must exceed vice multiplier")
    penalty=numeric(ownership_weight,"ownership weight",0,100)
    if mode=="GL" and penalty<=0: raise ValueError("GL requires a positive explicit ownership weight")
    limits=rules["role_limits"]
    if not isinstance(limits,dict) or set(limits)!=set(ROLES): raise ValueError("Every role limit required")
    for role in ROLES:
        a=limits[role]
        if not isinstance(a,list) or len(a)!=2 or any(type(x)!=int for x in a) or not 0<=a[0]<=a[1]<=11: raise ValueError("Invalid role bounds")
    players=report.get("players")
    if not isinstance(players,list) or len(players)!=22 or report.get("research_only") is not True:
        raise ValueError("Saved 22-player analysis required")
    observed={p["id"]:p for p in players}
    if len(observed)!=22: raise ValueError("Analysis identities invalid")
    ids=set()
    means=[]; scores=[]; credits=[]; ownership=[]; rows=[]
    for p in pool:
        if not isinstance(p,dict) or set(p)!={"id","role","credits","ownership","side","source"}: raise ValueError("Exact player evidence fields required")
        pid=p["id"]
        if not isinstance(pid,str) or pid not in observed or pid in ids: raise ValueError("Pool must match saved analysis exactly")
        ids.add(pid); o=observed[pid]
        if p["side"]!=o["side"] or p["role"] not in ROLES or not isinstance(p["source"],str) or not p["source"].strip() or len(p["source"])>1000:
            raise ValueError("Player side, role and evidence source required")
        cr=credit_units(p["credits"])/100
        if not 0.1<=cr<=50:raise ValueError("Invalid credit")
        own=numeric(p["ownership"],"ownership percentage",0,100)
        mean=numeric(o["mean"],"model mean",-10000,10000)
        q=o["quantiles"]
        if not isinstance(q,list) or len(q)!=3: raise ValueError("Missing player quantiles")
        lo,med,hi=[numeric(x,"quantile",-10000,10000) for x in q]
        if not lo<=med<=hi: raise ValueError("Invalid quantiles")
        score=(mean+0.5*(hi-mean)-penalty*own/100) if mode=="GL" else (mean+0.5*(lo-mean))
        rows.append({**p,"name":o["name"],"mean":mean,"p10":lo,"p90":hi})
        credits.append(cr); ownership.append(own); means.append(mean); scores.append(score)
    n=22
    mat=[]; lower=[]; upper=[]
    def constraint(a,l,u): mat.append(a); lower.append(l); upper.append(u)
    def xrow(values): return list(values)+[0]*(2*n)
    constraint(xrow([1]*n),11,11)
    constraint(xrow([credit_units(value) for value in credits]),min_credits,max_credits)
    for side in ("A","B"): constraint(xrow([int(p["side"]==side) for p in rows]),0,maximum)
    for role in ROLES: constraint(xrow([int(p["role"]==role) for p in rows]),*limits[role])
    constraint([0]*n+[1]*n+[0]*n,1,1)
    constraint([0]*(2*n)+[1]*n,1,1)
    for i in range(n):
        a=[0]*(3*n);a[i]=-1;a[n+i]=1;a[2*n+i]=1;constraint(a,-np.inf,0)
    objective=np.array(scores+[s*(cm-1) for s in scores]+[s*(vm-1) for s in scores])
    result=milp(-objective,integrality=np.ones(3*n),bounds=Bounds(0,1),constraints=LinearConstraint(np.asarray(mat),lower,upper),options={"time_limit":8})
    if result.status!=0 or result.x is None: raise ValueError("No proven optimal lineup under supplied rules")
    z=np.rint(result.x).astype(int)
    if np.max(np.abs(result.x-z))>1e-5 or np.any(np.asarray(mat)@z<np.asarray(lower)-1e-6) or np.any(np.asarray(mat)@z>np.asarray(upper)+1e-6): raise RuntimeError("Solver verification failed")
    selected=[dict(rows[i],captain=bool(z[n+i]),vice_captain=bool(z[2*n+i])) for i in range(n) if z[i]]
    weights=[(1+(cm-1)*z[n+i]+(vm-1)*z[2*n+i])*z[i] for i in range(n)]
    order=report.get("player_ids",[])
    covariance=np.asarray(report.get("covariance",[]),dtype=float)
    variance=None
    if len(order)==22 and set(order)==ids and covariance.shape==(22,22) and np.isfinite(covariance).all():
        w=np.array([weights[[p["id"] for p in rows].index(pid)] for pid in order])
        variance=max(0,float(w@covariance@w))
    return {"status":"OPTIMAL_RESEARCH_LINEUP","mode":mode,"players":selected,"credits":round(sum(p["credits"] for p in selected),4),"modeled_partial_score_mean":float(np.dot(weights,means)),"modeled_partial_score_variance":variance,"objective":float(objective@z),"rank_probability":None,"guaranteed_unique":False,"rules":rules,"ownership_weight":penalty,"platform_evidence_status":"CALLER_SUPPLIED_UNVERIFIED","limitations":"Additive mean/quantile and ownership objective; covariance is a diagnostic, not a joint-tail optimization. Partial delivery scoring excludes fielding and is not calibrated fantasy or contest ranking. Caller-supplied roles, credits, ownership and rules are not independent platform evidence.","source":"SAVED_MATCH_RESEARCH_AND_CALLER_ATTESTED_CONTEST_EVIDENCE"}
