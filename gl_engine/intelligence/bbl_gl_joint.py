"""Exact-credit, role and side constrained joint-tail BBL research optimizer.

All feasible XIs and ordered C/VC pairs are screened on proposal samples.
A bounded shortlist is evaluated on a disjoint selection block; a third block
reports the selected lineup without reuse for selection. This is not an exact
empirical-tail global optimum or a calibrated contest-rank model.
"""
from itertools import combinations,islice
from decimal import Decimal
import math
import numpy as np
from .lineup_research import credit_units, numeric, ROLES

def optimize_joint(samples,ids,pool,rules,*,shortlist=200,allow_missing_ownership=False):
    ids=list(ids);x=np.asarray(samples,float);n=len(ids)
    if not 22<=n<=24 or len(set(ids))!=n or x.ndim!=2 or x.shape[1]!=n or len(x)<24 or not np.isfinite(x).all():
        raise ValueError("Require aligned 22-24 participant joint samples and at least 24 trajectories")
    if not isinstance(pool,list) or len(pool)!=n or not isinstance(rules,dict):
        raise ValueError("Exact participant pool and contest rules required")
    if type(shortlist)!=int or not 1<=shortlist<=400:raise ValueError("Shortlist must be 1-400 per credit target")
    if type(allow_missing_ownership)!=bool:raise ValueError("Invalid ownership policy")
    required={"source","credit_budget","exact_credit_targets","role_limits","max_per_side"}
    optional={"max_captain_ownership","max_vice_ownership"}
    if not required<=set(rules) or set(rules)-required-optional or not isinstance(rules["source"],str) or not rules["source"].strip():
        raise ValueError("Explicit sourced contest rules required")
    budget=credit_units(rules["credit_budget"])
    targets=sorted(set(credit_units(v) for v in rules["exact_credit_targets"]))
    if not targets or any(v not in (8250,8350) or v>budget for v in targets):
        raise ValueError("Exact credit targets must be 82.5/83.5 and within budget")
    if type(rules["max_per_side"])!=int or rules["max_per_side"] not in (6,7):
        raise ValueError("Require 6:5 or 7:4 team splits")
    cap=rules["max_per_side"];limits=rules["role_limits"]
    if set(limits)!=set(ROLES) or any(not isinstance(v,list) or len(v)!=2 or any(type(j)!=int for j in v) or not 0<=v[0]<=v[1]<=11 for v in limits.values()):
        raise ValueError("Explicit role bounds required")
    by={p.get("id"):p for p in pool}
    if len(by)!=n or set(by)!=set(ids):raise ValueError("Pool must exactly match sample identity order")
    rows=[by[i] for i in ids];missing=[]
    fields={"id","name","side","role","credits","ownership","captain_ownership","vice_ownership","eligible","source"}
    for p in rows:
        if set(p)!=fields or p["role"] not in ROLES or p["side"] not in ("A","B") or type(p["eligible"])!=bool or not isinstance(p["source"],str) or not p["source"].strip():
            raise ValueError("Incomplete player role/credit/eligibility evidence")
        if not isinstance(p["name"],str) or not p["name"].strip() or not 10<=credit_units(p["credits"])<=5000:raise ValueError("Invalid player name/credit")
        for k in ("ownership","captain_ownership","vice_ownership"):
            if p[k] is None:
                if p["eligible"]:missing.append({"id":p["id"],"field":k})
            else:numeric(p[k],k,0,100)
    if missing and not allow_missing_ownership:raise ValueError("Separate player, captain and vice ownership required")
    cr=np.array([credit_units(p["credits"]) for p in rows]);side=np.array([p["side"]=="A" for p in rows]);roles=np.array([ROLES.index(p["role"]) for p in rows])
    eligible=np.flatnonzero([p["eligible"] for p in rows]).tolist()
    if len(eligible)<11:raise ValueError("Insufficient platform-eligible participants")
    def leverage(field,floor):
        return np.array([0. if p[field] is None else math.log(100/max(floor,p[field])) for p in rows])
    sel=leverage("ownership",2);cl=leverage("captain_ownership",.2);vl=leverage("vice_ownership",.2)
    c_ok=np.ones(n,bool);v_ok=np.ones(n,bool)
    for key,field,mask in (("max_captain_ownership","captain_ownership",c_ok),("max_vice_ownership","vice_ownership",v_ok)):
        if key in rules:
            lim=numeric(rules[key],key,0,100);mask[:]=[p[field] is not None and p[field]<=lim for p in rows]
    # Three nonoverlapping scenario blocks; all selection decisions precede audit.
    k=len(x)//3;proposal=x[:k];selection=x[k:2*k];audit=x[2*k:]
    mu=proposal.mean(0);cov=np.cov(proposal,rowvar=False);diag=np.diag(cov)
    ci,vi=np.where(~np.eye(11,dtype=bool))
    counts={str(t/100):0 for t in targets};pairs=0;best={t:[] for t in targets}
    itr=combinations(eligible,11)
    while True:
        block=list(islice(itr,20000))
        if not block:break
        z=np.array(block,dtype=np.int16);cost=cr[z].sum(1);split=side[z].sum(1)
        good=np.isin(cost,targets)&(split>=11-cap)&(split<=cap)
        for j,role in enumerate(ROLES):
            v=(roles[z]==j).sum(1);lo,hi=limits[role];good&=(v>=lo)&(v<=hi)
        z=z[good];cost=cost[good]
        for t in targets:
            q=z[cost==t];counts[str(t/100)]+=len(q)
            if not len(q):continue
            a=q[:,ci];b=q[:,vi]
            valid=c_ok[a]&v_ok[b];pairs+=int(valid.sum())
            mean=mu[q].sum(1);sums=cov[q[:,:,None],q[:,None,:]].sum(2)
            var=sums.sum(1)[:,None]+2*sums[:,ci]+sums[:,vi]+diag[a]+.25*diag[b]+cov[a,b]
            bonus=.7*sel[q].sum(1)[:,None]+3*cl[a]+3*vl[b]
            score=mean[:,None]+mu[a]+.5*mu[b]+1.645*np.sqrt(np.maximum(var,0))+bonus
            score[~valid]=-np.inf
            flat=score.ravel();goodidx=np.flatnonzero(np.isfinite(flat))
            if not len(goodidx):continue
            take=min(shortlist,len(goodidx));top=goodidx[np.argpartition(flat[goodidx],-take)[-take:]]
            for j in top:
                row,pair=divmod(int(j),110);best[t].append((float(flat[j]),tuple(map(int,q[row])),int(a[row,pair]),int(b[row,pair]),float(bonus[row,pair])))
            best[t]=sorted(best[t],key=lambda a:(-a[0],a[1],a[2],a[3]))[:shortlist]
    candidates=[(t,*v) for t in targets for v in best[t]]
    if not candidates:raise ValueError("No feasible exact-credit XI and C/VC under supplied constraints")
    evaluated=[]
    for t,proxy,xi,c,v,bonus in candidates:
        w=np.zeros(n);w[list(xi)]=1;w[c]=2;w[v]=1.5
        totals=selection@w;score=float(np.quantile(totals,.95))+bonus
        evaluated.append((score,t,xi,c,v,bonus,proxy,w))
    evaluated.sort(key=lambda a:(-a[0],a[1],a[2],a[3],a[4]))
    score,t,xi,c,v,bonus,proxy,w=evaluated[0]
    totals=audit@w
    # Independently recompute exact constraints on returned selection.
    assert len(xi)==len(set(xi))==11 and c!=v and c in xi and v in xi and int(cr[list(xi)].sum())==t
    assert 11-cap<=int(side[list(xi)].sum())<=cap
    for j,role in enumerate(ROLES):assert limits[role][0]<=int((roles[list(xi)]==j).sum())<=limits[role][1]
    chosen=[{**rows[i],"captain":i==c,"vice_captain":i==v} for i in xi]
    return {"status":"CONSTRAINT_VERIFIED_RESEARCH_LINEUP" if not missing else "OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY",
        "research_only":True,"players":chosen,"captain":ids[c],"vice_captain":ids[v],"credits":t/100,
        "side_counts":{"A":int(side[list(xi)].sum()),"B":11-int(side[list(xi)].sum())},
        "feasible_xis_by_credits":counts,"ordered_pairs_screened":pairs,"shortlisted_pairs":len(candidates),
        "scenario_blocks":{"proposal":len(proposal),"selection":len(selection),"audit":len(audit)},
        "audit_mean":float(totals.mean()),"audit_quantiles":np.quantile(totals,[.5,.75,.9,.95,.99]).tolist(),
        "selection_objective":score,"ownership_bonus":bonus,"ownership_missing":missing,
        "constraints_verified":True,"platform_evidence_status":"CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
        "guaranteed_unique":False,"rank_probability":None,"promotion":False,
        "objective":"Proposal normal P95 proxy; shortlist empirical P95 + separate C/VC and player ownership log leverage; holdout diagnostics only",
        "limitations":["Bounded shortlist, not global empirical optimum","Joint scenario holdout is not independent match evidence","Missing ownership is neutral only in explicitly requested diagnostic mode","No contest-field calibration or rank guarantee"]}
