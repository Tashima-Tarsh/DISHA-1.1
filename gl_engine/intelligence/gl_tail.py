"""Research-only top-0.1% objective using aligned match draws and constrained field.

No inferred contest rules, no manual ownership penalty, no guaranteed rank.
Field marginals are fitted to supplied selection percentages; captain weights
use supplied captain percentages. Missing VC market is explicitly simulated
under two alternative models. The empirical field is not the actual contest.
"""
import itertools
import math
import numpy as np
from scipy.optimize import minimize, milp, Bounds, LinearConstraint
from scipy.special import logsumexp, expit
from scipy import sparse

ROLES=('WK','BAT','AR','BOWL')
def feasible_rosters(pool,rules):
    if len(pool)!=22 or len({p['id'] for p in pool})!=22:raise ValueError('22 distinct scenario players required')
    if set(rules)!={'credit_budget','max_per_side','role_limits','captain_multiplier','vice_multiplier','source'} or not rules['source']:raise ValueError('Exact sourced contest constraints required')
    credits=np.array([p['credits'] for p in pool],float)
    if not np.isfinite(credits).all() or (credits<=0).any():raise ValueError('Missing valid credit')
    if any(p['side'] not in ('A','B') or p['role'] not in ROLES for p in pool):raise ValueError('Invalid player role or side')
    maximum=rules['max_per_side'];budget=rules['credit_budget']
    if type(maximum)!=int or not 6<=maximum<=11 or not np.isfinite(budget) or budget<=0:raise ValueError('Invalid roster constraints')
    if set(rules['role_limits'])!=set(ROLES):raise ValueError('All role bounds required')
    for v in rules['role_limits'].values():
        if len(v)!=2 or any(type(n)!=int for n in v) or not 0<=v[0]<=v[1]<=11:raise ValueError('Invalid role limits')
    cm,vm=rules['captain_multiplier'],rules['vice_multiplier']
    if not 1<vm<cm<=5:raise ValueError('Invalid captain multipliers')
    groups=[np.array([p['side']==s for p in pool]) for s in ('A','B')]
    roles=[np.array([p['role']==r for p in pool]) for r in ROLES]
    rows=[]
    it=itertools.combinations(range(22),11)
    while True:
        batch=list(itertools.islice(it,8192))
        if not batch:break
        idx=np.asarray(batch,dtype=np.int8)
        ok=(credits[idx].sum(1)<=budget+1e-8)
        for g in groups:ok &= g[idx].sum(1)<=maximum
        for role,g in zip(ROLES,roles):
            lo,hi=rules['role_limits'][role];counts=g[idx].sum(1);ok &= (counts>=lo)&(counts<=hi)
        if ok.any():rows.append(idx[ok])
    if not rows:raise ValueError('No feasible team under supplied constraints')
    return np.concatenate(rows)

def fit_field(rosters,pool,field_size=50000,seed=123):
    if type(field_size)!=int or not 10000<=field_size<=200000:raise ValueError('At least 10000 field draws required')
    own=np.array([p['ownership'] for p in pool],float)/100
    cap=np.array([p['captain_pct'] for p in pool],float)/100
    if not np.isfinite(own).all() or not np.isfinite(cap).all() or np.any((own<0)|(own>1)|(cap<0)|(cap>own+1e-8)) or cap.sum()<=0:raise ValueError('Valid supplied ownership and captain percentages required')
    n=len(pool);m=len(rosters)
    # Exact feasible-roster support. Soft marginal matching handles pre-toss ownership
    # that includes omitted players; the residual is reported rather than hidden.
    X=np.zeros((m,n),dtype=np.float32);X[np.arange(m)[:,None],rosters]=1
    logits=np.log(np.clip(own,1e-5,1-1e-5)/np.clip(1-own,1e-5,1))
    from scipy.optimize import brentq
    shift=brentq(lambda b:expit(logits+b).sum()-11,-40,40)
    target=expit(logits+shift)
    ridge=0.005
    def loss(w):
        z=X@w;norm=logsumexp(z);p=np.exp(z-norm)
        return float(norm-target@w+ridge*(w@w)/2),np.asarray(p@X-target+ridge*w,float)
    fit=minimize(loss,logits,method='L-BFGS-B',jac=True,options={'maxiter':200,'ftol':1e-9})
    if not fit.success:raise RuntimeError('Ownership field fit did not converge')
    z=X@fit.x;prob=np.exp(z-logsumexp(z));marginal=prob@X
    rng=np.random.default_rng(seed)
    picks=rosters[rng.choice(m,size=field_size,p=prob)]
    # Empirical captain rates are fitted conditionally on selected roster support.
    # VC is absent in the saved report; both alternatives are sensitivity scenarios.
    captarget=cap/cap.sum()
    initial=np.log(np.clip(cap/np.maximum(own,1e-5),1e-6,None))
    weights=initial.copy()
    def conditional(w):
        z=w[picks];q=np.exp(z-logsumexp(z,axis=1)[:,None])
        marg=np.bincount(picks.ravel(),weights=q.ravel(),minlength=n)/field_size
        return q,marg
    def closs(w):
        q,marg=conditional(w)
        return float(logsumexp(w[picks],axis=1).mean()-captarget@w+ridge*(w@w)/2),marg-captarget+ridge*w
    cfit=minimize(closs,weights,jac=True,method='L-BFGS-B',options={'maxiter':200,'ftol':1e-9})
    if not cfit.success:raise RuntimeError('Captain field fit did not converge')
    cq,cmarg=conditional(cfit.x)
    cindex=np.minimum((rng.random(field_size)[:,None]>np.cumsum(cq,axis=1)).sum(1),10)
    ci=picks[np.arange(field_size),cindex]
    models={}
    for kind in ('uniform_conditional','captain_proxy_conditional'):
        vq=np.ones_like(cq) if kind=='uniform_conditional' else np.exp(cfit.x[picks]-np.max(cfit.x))
        vq[np.arange(field_size),cindex]=0;vq/=vq.sum(1)[:,None]
        vi=picks[np.arange(field_size),np.minimum((rng.random(field_size)[:,None]>np.cumsum(vq,axis=1)).sum(1),10)]
        models[kind]=(picks,ci,vi)
    return models,{'field_draws':field_size,'feasible_rosters':m,'raw_ownership_sum':float(own.sum()),'target_ownership':target.tolist(),'fitted_ownership':marginal.tolist(),'ownership_rmse':float(np.sqrt(np.mean((marginal-target)**2))),'captain_target':captarget.tolist(),'captain_fitted':cmarg.tolist(),'captain_rmse':float(np.sqrt(np.mean((cmarg-captarget)**2))),'vc_market_observed':False}

def threshold_scores(samples,field,rules):
    picks,ci,vi=field
    n=samples.shape[1];f=len(picks)
    weights=np.zeros((f,n),np.float32);weights[np.arange(f)[:,None],picks]=1
    weights[np.arange(f),ci]+=rules['captain_multiplier']-1
    weights[np.arange(f),vi]+=rules['vice_multiplier']-1
    # Conservative ties: exceed the empirical 99.9th percentile score strictly.
    index=math.ceil(.999*f)-1
    thresholds=[]
    for i in range(0,len(samples),32):
        scores=np.asarray(samples[i:i+32],np.float32)@weights.T
        thresholds.extend(np.partition(scores,index,axis=1)[:,index].tolist())
    return np.asarray(thresholds,float)

def solve_tail(scenarios,pool,rules,*,field_size=50000,seed=123,time_limit=90):
    ids=[p['id'] for p in pool]
    if not scenarios or set(scenarios)-{'A','B'}:raise ValueError('One confirmed or two pre-toss batting-first scenarios required')
    rosters=feasible_rosters(pool,rules);field,diagnostics=fit_field(rosters,pool,field_size,seed)
    data={}
    for side,record in scenarios.items():
        order=record['player_ids'];raw=np.asarray(record['joint_samples'],float)
        if len(order)!=22 or set(order)!=set(ids) or raw.ndim!=2 or raw.shape[1]!=22 or len(raw)<200 or not np.isfinite(raw).all():raise ValueError('Aligned joint draws required; no fabricated samples')
        samples=raw[:,[order.index(pid) for pid in ids]]
        # Disjoint, reproducible simulation partitions for selection and evaluation.
        perm=np.random.default_rng(seed+(1 if side=='A' else 2)).permutation(len(samples))
        ntrain=len(samples)//2
        for key,dist in field.items():
            thresh=threshold_scores(samples,dist,rules)
            data[(side,key)]=(samples[perm[:ntrain]],thresh[perm[:ntrain]],samples[perm[ntrain:]],thresh[perm[ntrain:]])
    n=22;cm=rules['captain_multiplier'];vm=rules['vice_multiplier']
    # x,c,v followed by one binary indicator per training scenario and robust rate t.
    total=sum(len(v[0]) for v in data.values());dim=3*n+total+1
    rr=[];cc=[];vv=[];lower=[];upper=[]
    def row(coeff,lo,hi):
        j=len(lower)
        for k,v in coeff.items():
            if v:rr.append(j);cc.append(k);vv.append(v)
        lower.append(lo);upper.append(hi)
    row({i:1 for i in range(n)},11,11)
    row({i:p['credits'] for i,p in enumerate(pool)},-np.inf,rules['credit_budget'])
    for side in ('A','B'):row({i:1 for i,p in enumerate(pool) if p['side']==side},0,rules['max_per_side'])
    for role in ROLES:row({i:1 for i,p in enumerate(pool) if p['role']==role},*rules['role_limits'][role])
    for offset in (n,2*n):row({offset+i:1 for i in range(n)},1,1)
    for i in range(n):row({i:-1,n+i:1,2*n+i:1},-np.inf,0)
    offset=3*n
    for key,(samples,thresholds,_,_) in data.items():
        group=[]
        for scores,q in zip(samples,thresholds):
            a=np.concatenate([scores,(cm-1)*scores,(vm-1)*scores])
            bound=float(np.minimum(a,0).sum());m=max(0,float(q+1e-4-bound))
            coef={i:float(v) for i,v in enumerate(a)}
            coef[offset]=-m
            row(coef,float(q+1e-4-m),np.inf)
            group.append(offset);offset+=1
        row({**{i:1/len(group) for i in group},dim-1:-1},0,np.inf)
    obj=np.zeros(dim);obj[-1]=-1
    mat=sparse.coo_matrix((vv,(rr,cc)),shape=(len(lower),dim)).tocsc()
    res=milp(obj,integrality=np.r_[np.ones(dim-1),0],bounds=Bounds(np.zeros(dim),np.ones(dim)),constraints=LinearConstraint(mat,lower,upper),options={'time_limit':time_limit,'mip_rel_gap':0.01})
    if res.x is None:raise RuntimeError('Tail optimizer produced no feasible incumbent')
    x=np.rint(res.x[:3*n]).astype(int)
    if not np.isin(x,[0,1]).all():raise RuntimeError('Nonbinary solution')
    chosen=np.flatnonzero(x[:n]);c=np.flatnonzero(x[n:2*n]);v=np.flatnonzero(x[2*n:])
    if len(chosen)!=11 or len(c)!=1 or len(v)!=1 or c[0]==v[0] or c[0] not in chosen or v[0] not in chosen or not np.any(np.all(rosters==chosen,axis=1)):raise RuntimeError('Roster verification failed')
    w=x[:n]+(cm-1)*x[n:2*n]+(vm-1)*x[2*n:]
    def assess(samples,thresholds):
        scores=samples@w;wins=int(np.sum(scores>thresholds+1e-4))
        return {'scenarios':len(scores),'strict_top_tail_hits':wins,'modeled_rate':wins/len(scores),'mean':float(scores.mean()),'p90':float(np.quantile(scores,.9))}
    result={str(k):{'selection':assess(a,b),'independent_simulation':assess(c_,d)} for k,(a,b,c_,d) in data.items()}
    return {'status':'CONDITIONAL_SYNTHETIC_FIELD_TAIL_RESEARCH','objective':'MAXIMIZE_WORST_CASE_EMPIRICAL_TOP_0_1_PERCENT_RATE','players':[dict(pool[i],captain=bool(x[n+i]),vice_captain=bool(x[2*n+i])) for i in chosen],'credits':float(sum(pool[i]['credits'] for i in chosen)),'field_fit':diagnostics,'validation':result,'solver_status':int(res.status),'solver_gap':float(res.mip_gap) if getattr(res,'mip_gap',None) is not None and np.isfinite(res.mip_gap) else None,'proven_optimal':res.status==0 and float(getattr(res,'mip_gap',1))<=1e-9,'rank_probability_calibrated':False,'rules':rules,'limitations':'Previous XI and partial scoring if supplied by pre-toss report. No observed actual competing rosters or VC percentages. Conditional simulated field only; not calibrated contest probability.'}
