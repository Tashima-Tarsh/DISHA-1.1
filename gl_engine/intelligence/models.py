"""Executable research reference kernels, not production-certified cricket forecasts.
No network access or real match data. Training examples must be supplied by caller.
"""
import math
import numpy as np
from scipy import stats, optimize
from scipy.special import softmax, logsumexp
from sklearn.linear_model import ElasticNet, LogisticRegression
from sklearn.ensemble import GradientBoostingRegressor


def arr(x):
    a=np.asarray(x,dtype=float)
    if not a.size or not np.isfinite(a).all(): raise ValueError('empty/nonfinite input')
    return a

def prob(x):
    a=arr(x)
    if a.ndim!=1 or np.any(a<0) or a.sum()<=0: raise ValueError('invalid weights')
    return a/a.sum()

def simplex(x):
    a=arr(x)
    if np.any(a<0) or not np.allclose(a.sum(axis=-1),1): raise ValueError('invalid simplex')
    return a

def m01(x,w):
    x,w=arr(x),prob(w)
    if x.shape!=w.shape: raise ValueError('shape mismatch')
    mu=w@x
    return {'mean':float(mu),'variance':float(w@((x-mu)**2)), 'ess':float(1/(w@w))}

def m02(age,half_life):
    a=arr(age)
    if half_life<=0 or np.any(a<0): raise ValueError('invalid age/half-life')
    return np.exp2(-a/half_life)

def m03(x,shrinkage=0.1):
    x=arr(x)
    if x.ndim!=2 or len(x)<2 or not 0<=shrinkage<=1: raise ValueError('invalid matrix')
    s=np.atleast_2d(np.cov(x,rowvar=False,bias=True));return (1-shrinkage)*s+shrinkage*np.diag(np.diag(s))

def m04(samples,q,threshold):
    x,q=arr(samples).ravel(),arr(q)
    if np.any((q<0)|(q>1)): raise ValueError('quantile range')
    return {'cdf':float(np.mean(x<=threshold)),'quantiles':np.quantile(x,q,method='inverted_cdf')}

def m05(samples,y,p=None,event=None,q=.5,pred=None):
    x=np.sort(arr(samples).ravel());n=len(x)
    if not 0<q<1: raise ValueError('q')
    out={'crps':float(np.mean(abs(x-y))-np.dot(2*np.arange(1,n+1)-n-1,x)/n**2)}
    if pred is not None:
        u=y-pred;out['pinball']=float(u*(q-(u<0)))
    if p is not None:
        if not 0<=p<=1 or event not in (0,1): raise ValueError('invalid event')
        out['brier']=(p-event)**2
    return out

def m06(k,n,a=1,b=1):
    if not (0<=k<=n and int(k)==k and int(n)==n and a>0 and b>0): raise ValueError('counts/prior')
    A,B=a+k,b+n-k;return {'alpha':A,'beta':B,'mean':A/(A+B)}

def m07(counts,prior):
    c,a=arr(counts),arr(prior)
    if c.shape!=a.shape or np.any(c<0) or np.any(c%1) or np.any(a<=0): raise ValueError('counts/prior')
    return prob(c+a)

def m08(X,y,bat,bowl,n_classes,penalty=2.):
    """Gaussian-prior MAP multinomial random-effects model; unseen IDs zero effect."""
    X=arr(X); y=np.asarray(y,int);bat=np.asarray(bat);bowl=np.asarray(bowl)
    if len(X)!=len(y) or len(y)!=len(bat) or len(y)!=len(bowl) or penalty<=0 or n_classes<2 or np.any((y<0)|(y>=n_classes)): raise ValueError('invalid fit inputs')
    b1,b2=np.unique(bat),np.unique(bowl)
    def design(x,b,c):
        x=arr(x);return np.column_stack([np.ones(len(x)),x,np.asarray(b)[:,None]==b1,np.asarray(c)[:,None]==b2])
    D=design(X,bat,bowl);Y=np.eye(n_classes)[y]
    def obj(w):
        W=w.reshape(D.shape[1],n_classes);z=D@W;p=softmax(z,axis=1)
        loss=np.sum(logsumexp(z,axis=1)-np.sum(Y*z,axis=1))+.5*penalty*np.sum(W[1:]**2)
        g=D.T@(p-Y);g[1:]+=penalty*W[1:];return loss,g.ravel()
    fit=optimize.minimize(obj,np.zeros(D.shape[1]*n_classes),jac=True,method='L-BFGS-B')
    if not fit.success: raise RuntimeError(fit.message)
    W=fit.x.reshape(D.shape[1],n_classes)
    return lambda x,b,c:softmax(design(x,b,c)@W,axis=1)

def m09(X,y,exposure,family='poisson',dispersion=2.):
    X,y,e=arr(X),arr(y),arr(exposure);D=np.column_stack([np.ones(len(X)),X])
    if y.shape!=e.shape or len(y)!=len(X) or np.any(y<0) or np.any(y%1) or np.any(e<0) or np.any((e==0)&(y>0)) or dispersion<=0: raise ValueError('invalid counts/exposure')
    if family not in ('poisson','negative_binomial'): raise ValueError('family')
    mask=e>0
    if not mask.any(): raise ValueError('no positive exposure')
    def objective(b):
        mu=np.exp(np.clip(D[mask]@b,-25,25))*e[mask]
        ll=stats.poisson.logpmf(y[mask],mu) if family=='poisson' else stats.nbinom.logpmf(y[mask],dispersion,dispersion/(dispersion+mu))
        return -ll.sum()+1e-4*(b@b)
    f=optimize.minimize(objective,np.zeros(D.shape[1]),method='L-BFGS-B')
    if not f.success: raise RuntimeError(f.message)
    def predict(x,ex):
        ex=arr(ex)
        if np.any(ex<0): raise ValueError('exposure')
        return np.exp(np.clip(np.column_stack([np.ones(len(x)),arr(x)])@f.x,-25,25))*ex
    return predict

def m10(X,events):
    """Discrete hazard on caller-supplied at-risk rows, censoring coded as no event."""
    X,y=arr(X),np.asarray(events)
    if not np.isin(y,[0,1]).all(): raise ValueError('event labels')
    fit=LogisticRegression(max_iter=1000).fit(X,y)
    def predict(x):
        h=fit.predict_proba(arr(x))[:,1];return {'hazard':h,'survival':np.cumprod(1-h)}
    return predict

def m11(X,y,alpha=.1,l1_ratio=.5):
    return ElasticNet(alpha=alpha,l1_ratio=l1_ratio,max_iter=10000).fit(arr(X),arr(y))

def m12(X,y,backend='xgboost',seed=42):
    if backend=='xgboost':
        from xgboost import XGBRegressor
        f=XGBRegressor(n_estimators=20,max_depth=2,n_jobs=1,random_state=seed,verbosity=0)
    elif backend=='lightgbm':
        from lightgbm import LGBMRegressor
        f=LGBMRegressor(n_estimators=20,max_depth=2,n_jobs=1,random_state=seed,verbosity=-1,min_child_samples=2)
    elif backend=='catboost':
        from catboost import CatBoostRegressor
        f=CatBoostRegressor(iterations=20,depth=2,random_seed=seed,thread_count=1,verbose=False,allow_writing_files=False)
    else: raise ValueError('unknown backend')
    return f.fit(arr(X),arr(y))

def m13(X,y,quantiles=(.1,.5,.9),seed=42):
    q=arr(quantiles)
    if np.any((q<=0)|(q>=1)) or np.any(np.diff(q)<=0): raise ValueError('quantiles')
    fs=[GradientBoostingRegressor(loss='quantile',alpha=float(a),n_estimators=20,max_depth=2,random_state=seed).fit(arr(X),arr(y)) for a in q]
    return lambda x:np.sort(np.column_stack([f.predict(arr(x)) for f in fs]),axis=1)

def m14(X,y):
    """Heteroscedastic Gaussian likelihood; continuous real-valued target."""
    X,y=arr(X),arr(y);D=np.column_stack([np.ones(len(X)),X]);k=D.shape[1]
    def obj(b):
        mu=D@b[:k];ls=np.clip(D@b[k:],-8,8);return np.sum(ls+.5*((y-mu)*np.exp(-ls))**2)+.01*(b@b)
    init=np.r_[np.linalg.lstsq(D,y,rcond=None)[0],np.zeros(k)]
    fit=optimize.minimize(obj,init,method='L-BFGS-B')
    if not fit.success: raise RuntimeError(fit.message)
    def predict(x):
        d=np.column_stack([np.ones(len(x)),arr(x)]);return d@fit.x[:k],np.exp(np.clip(d@fit.x[k:],-8,8))
    return predict

def m15(n_tokens,kind='gru',width=16,seed=42):
    import torch
    from torch import nn
    torch.manual_seed(seed)
    if kind not in ('gru','transformer'): raise ValueError('kind')
    class Model(nn.Module):
        def __init__(self):
            super().__init__();self.emb=nn.Embedding(n_tokens,width);self.pos=nn.Embedding(4096,width)
            self.encoder=nn.GRU(width,width,batch_first=True) if kind=='gru' else nn.TransformerEncoder(nn.TransformerEncoderLayer(width,2,2*width,dropout=0,batch_first=True),1)
            self.out=nn.Linear(width,n_tokens)
        def forward(self,x):
            h=self.emb(x)+self.pos(torch.arange(x.shape[1],device=x.device));n=x.shape[1]
            z=self.encoder(h)[0] if kind=='gru' else self.encoder(h,mask=torch.triu(torch.ones(n,n,device=x.device,dtype=torch.bool),diagonal=1));return self.out(z)
    return Model()

def m16(n_features,width=16,seed=42):
    import torch
    from torch import nn
    torch.manual_seed(seed)
    class Graph(nn.Module):
        def __init__(self):
            super().__init__();self.self_proj=nn.Linear(n_features,width);self.neighbor=nn.Linear(n_features,width,bias=False)
        def forward(self,x,adj):
            if torch.any(adj<0): raise ValueError('negative edges')
            a=adj/adj.sum(-1,keepdim=True).clamp_min(1e-12);return torch.relu(self.self_proj(x)+self.neighbor(a@x))
    return Graph()

def m17(distributions,weights):
    p=simplex(distributions);w=prob(weights)
    if p.shape[0]!=len(w): raise ValueError('shape')
    return np.tensordot(w,p,axes=1)

def m18(residuals,pred,alpha=.1):
    r=np.sort(abs(arr(residuals).ravel()));p=arr(pred)
    if not 0<alpha<1: raise ValueError('alpha')
    k=math.ceil((len(r)+1)*(1-alpha));q=r[k-1] if k<=len(r) else np.inf
    return p-q,p+q

def m19(identity,status,allowed):
    if allowed is False or status=='excluded': return 'excluded'
    return 'eligible' if identity=='verified' and status=='confirmed' and allowed is True else 'unknown'

def m20(logits,rng):
    """Sample a valid permutation using supplied conditional position logits."""
    z=arr(logits)
    if z.ndim!=2 or z.shape[0]!=z.shape[1]: raise ValueError('square logits')
    remaining=list(range(len(z)));order=[]
    for pos in range(len(z)):
        k=int(rng.choice(remaining,p=softmax(z[remaining,pos])));order.append(k);remaining.remove(k)
    return order

def m21(weights,rng,overs=20,cap=4):
    w=arr(weights)
    if w.ndim!=1 or np.any(w<0) or len(w)<2 or overs<0 or cap<1 or int(overs)!=overs or int(cap)!=cap or overs>len(w)*cap: raise ValueError('invalid allocation')
    remaining=np.full(len(w),cap,int);schedule=[]
    for t in range(overs):
        options=[]
        for i in range(len(w)):
            if remaining[i]==0 or (schedule and schedule[-1]==i): continue
            r=remaining.copy();r[i]-=1;left=overs-t-1
            max_counts=np.minimum(r,np.full(len(w),(left+1)//2));max_counts[i]=min(r[i],left//2)
            if max_counts.sum()>=left:options.append(i)
        if not options:raise ValueError('infeasible over schedule')
        ww=w[options];p=prob(ww) if ww.sum()>0 else np.ones(len(options))/len(options)
        i=int(rng.choice(options,p=p));schedule.append(i);remaining[i]-=1
    return schedule

def m22(regime_logits,event_distributions):
    return m17(event_distributions,softmax(arr(regime_logits)))

def m23(logits,allowed):
    z=arr(logits);mask=np.asarray(allowed,dtype=bool)
    if z.shape!=mask.shape or not mask.any(): raise ValueError('no valid events')
    out=np.zeros(z.shape);out[mask]=softmax(z[mask]);return out

def m24(logits,eligible):
    return m23(logits,eligible)

def m25(state,event):
    """Deterministic simplified innings accounting; no full dismissal taxonomy."""
    s=dict(state);kind=event['kind'];r=event.get('runs',0)
    if kind not in ('legal','wide','no_ball','wicket') or not isinstance(r,int) or r<0:raise ValueError('event')
    if s.get('complete',False): raise ValueError('innings completed')
    if kind in ('wide','no_ball') and r<1:raise ValueError('missing penalty')
    if kind=='wicket' and (s.get('free_hit',False) or r):raise ValueError('invalid simplified dismissal')
    s['runs']+=r;s['legal']+=kind in ('legal','wicket');s['wickets']+=kind=='wicket'
    s['free_hit']=kind=='no_ball' or (kind=='wide' and s.get('free_hit',False))
    s['complete']=s['legal']>=s['limit'] or s['wickets']>=10 or (s.get('target') is not None and s['runs']>=s['target'])
    return s

def m26(simulate,n,seed=42):
    if n<2 or int(n)!=n:raise ValueError('n >= 2')
    seeds=np.random.SeedSequence(seed).spawn(n);x=arr([simulate(np.random.default_rng(s)) for s in seeds]);return {'samples':x,'mean':x.mean(axis=0),'se':x.std(axis=0,ddof=1)/np.sqrt(n)}

def m27(marginals,corr,n,seed=42):
    R=arr(corr)
    if R.shape!=(len(marginals),len(marginals)) or not np.allclose(R,R.T) or not np.allclose(np.diag(R),1) or np.linalg.eigvalsh(R).min()<-1e-9:raise ValueError('invalid correlation')
    u=stats.norm.cdf(np.random.default_rng(seed).multivariate_normal(np.zeros(len(R)),R,n));return np.column_stack([np.quantile(arr(m),u[:,i]) for i,m in enumerate(marginals)])

def m28(particles,weights,likelihood,seed=42,threshold=.5):
    p=np.asarray(particles);w=prob(weights);l=arr(likelihood)
    if len(p)!=len(w) or l.shape!=w.shape or np.any(l<0):raise ValueError('particle shape')
    w=prob(w*l);ess=1/(w@w);resampled=ess<threshold*len(w)
    if resampled:
        p=p[np.random.default_rng(seed).choice(len(w),len(w),p=w)];w=np.ones(len(w))/len(w)
    return {'particles':p,'weights':w,'ess_before_resample':ess,'resampled':resampled}

def m29(samples,u,min_exceedances=30):
    x=arr(samples).ravel();e=x[x>u]-u
    if len(e)<min_exceedances:raise ValueError('insufficient tail observations')
    shape,_,scale=stats.genpareto.fit(e,floc=0)
    if not np.isfinite(shape) or not scale>0:raise ValueError('invalid tail fit')
    return {'shape':shape,'scale':scale,'exceedances':len(e),'status':'EXTRAPOLATION_NOT_CALIBRATED'}

def m30(statistics,rules):
    if not rules.get('version'):raise ValueError('rules version required')
    total=0.
    for field,weight in rules.get('linear',{}).items():total+=float(statistics[field])*float(weight)
    for field,bands in rules.get('highest_bonus',{}).items():
        valid=[(float(t),float(v)) for t,v in bands if statistics[field]>=t]
        if valid:total+=max(valid,key=lambda a:a[0])[1]
    if not np.isfinite(total):raise ValueError('score')
    return total

def m31(roster,selected,captain,vice,rules):
    ids=list(selected);errors=[];k=rules['size'];by={p['id']:p for p in roster}
    if len(by)!=len(roster) or len(ids)!=k or len(set(ids))!=k or not set(ids)<=by.keys():return ['invalid roster/selection']
    if captain==vice or captain not in ids or vice not in ids:errors.append('invalid captain assignment')
    ps=[by[i] for i in ids]
    if any(p.get('eligible') is not True for p in ps):errors.append('unverified player')
    if any(not np.isfinite(p['credit']) or p['credit']<0 for p in ps) or sum(p['credit'] for p in ps)>rules['budget']+1e-9:errors.append('budget')
    for role,(lo,hi) in rules['roles'].items():
        if not lo<=sum(p['role']==role for p in ps)<=hi:errors.append('role '+role)
    if any(p['role'] not in rules['roles'] for p in ps):errors.append('unknown role')
    for team in {p['team'] for p in ps}:
        if sum(p['team']==team for p in ps)>rules['team_max']:errors.append('team '+team)
    return errors

def m32(scores):
    x=arr(scores)
    if x.ndim!=2:raise ValueError('scenario x participant matrix')
    # Competition ranks (ties share the best rank) in O(n log n), not O(n²) memory.
    return stats.rankdata(-x, method='min', axis=1).astype(np.int64)

def m33(policy,ranks,scores,threshold=None):
    """Research/practice evaluation only; no monetary or entry routing."""
    r,s=arr(ranks),arr(scores)
    if r.shape!=s.shape:raise ValueError('shape')
    if policy=='mean_score':return float(s.mean())
    if policy=='mean_rank':return float(r.mean())
    if policy=='practice_top_k' and threshold is not None and threshold>=1:return float((r<=threshold).mean())
    raise ValueError('unknown research policy')

def m34(tasks):
    """Fail-closed DAG executor; tasks return explicit verified artifact envelopes."""
    results={};pending=dict(tasks)
    while pending:
        ready=[k for k,(deps,fn) in pending.items() if set(deps)<=results.keys()]
        if not ready:raise ValueError('missing dependency or cycle')
        for k in ready:
            deps,fn=pending.pop(k);inputs={d:results[d] for d in deps}
            if any(not a['verified'] for a in inputs.values()):raise ValueError('unverified dependency')
            out=fn(inputs)
            if not isinstance(out,dict) or out.get('verified') is not True or 'value' not in out:raise ValueError('unverified artifact')
            results[k]=out
    return results

def m35(dates,train_end,cal_end):
    d=np.asarray(dates,dtype='datetime64[ns]');a=np.datetime64(train_end,'ns');b=np.datetime64(cal_end,'ns')
    if np.isnat(d).any() or not a<b:raise ValueError('invalid chronological split')
    masks=(d<a,(d>=a)&(d<b),d>=b)
    if not all(m.any() for m in masks):raise ValueError('empty split')
    return tuple(np.flatnonzero(m) for m in masks)

def m36(reference,current,bins):
    r,c,b=arr(reference),arr(current),np.asarray(bins,float)
    if len(b)<2 or np.any(np.diff(b)<=0) or b[0]!=-np.inf or b[-1]!=np.inf:raise ValueError('bins must include entire support')
    p=prob(np.histogram(r,b)[0]+.5);q=prob(np.histogram(c,b)[0]+.5);return float(np.sum((p-q)*np.log(p/q)))

MODELS={f'M{i:02d}':globals()[f'm{i:02d}'] for i in range(1,37)}
def run(model_id,*args,**kwargs):
    if model_id not in MODELS:raise ValueError('unknown model')
    return MODELS[model_id](*args,**kwargs)
