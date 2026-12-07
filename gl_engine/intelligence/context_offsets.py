"""Calibrate venue and pair offsets over a pinned delivery model, with chronological model selection.

Fit a regularized multinomial logit offset on genuine relevant deliveries.
Choose shrinkage/feature scope only using chronological validation; final refit
is candidate inference, not an independently tested model. No pitch forecasts.
"""
import json
from datetime import date
import numpy as np
from scipy.optimize import minimize
from scipy.special import logsumexp
from scipy.sparse import csr_matrix
from .delivery import _documents,_eligible,classify,OUTCOMES,format_phase,venue_key,WICKET,load_model

def collect(source,draft):
    fmt=draft['format'];gender=draft['gender'];venue=venue_key(draft['venue'])
    limit=date.fromisoformat(draft['date'])
    sides={p[0]:p[2] for p in (line.split(' | ') for line in draft['pool'].splitlines() if line.strip())}
    rows=[]
    for mid,raw in _documents(source):
        doc=json.loads(raw);info=doc['info'];d=max(date.fromisoformat(x) for x in info['dates'])
        if not _eligible(info,gender,fmt) or d>=limit:continue
        at_venue=venue_key(info.get('venue'))==venue
        people=info['registry']['people']
        for n,inn in enumerate(doc['innings'],1):
            if inn.get('super_over'):continue
            free=False
            for ov in inn['overs']:
                phase=format_phase(ov['over'],fmt)
                for r in ov['deliveries']:
                    batter,bowler=people[r['batter']],people[r['bowler']]
                    cross=batter in sides and bowler in sides and sides[batter]!=sides[bowler]
                    if at_venue or cross:
                        outcome=classify(r)
                        if outcome is not None and not(free and outcome=='WICKET'):
                            keys=[]
                            if at_venue:keys+=['venue','venue_phase|'+phase,'venue_innings|'+str(n)]
                            if cross:keys+=['pair|'+batter+'|'+bowler]
                            rows.append((d,mid,batter,bowler,phase,free,n,OUTCOMES.index(outcome),keys))
                    ex=r.get('extras',{});free='noballs' in ex or (free and 'wides' in ex)
    return rows

def design(rows,features,base):
    index={k:i for i,k in enumerate(features)};rr=[];cc=[];prior=[];ys=[];valid=[]
    for r in rows:
        d,mid,a,b,phase,free,n,y,keys=r
        if 'batter='+a not in base.index or 'bowler='+b not in base.index:continue
        i=len(valid);valid.append(r);ys.append(y)
        p=base(batter_id=a,bowler_id=b,phase=phase,free_hit=free)
        prior.append(np.log(np.maximum(p,1e-30)))
        for k in keys:
            if k in index:rr.append(i);cc.append(index[k])
    return csr_matrix((np.ones(len(rr)),(rr,cc)),shape=(len(valid),len(features))),np.asarray(prior),np.asarray(ys,int),valid

def fit_offset(X,L,y,penalty):
    n,k=X.shape
    def fun(v):
        B=v.reshape(k,len(OUTCOMES));z=L+X@B;normal=logsumexp(z,axis=1)
        p=np.exp(z-normal[:,None]);p[np.arange(n),y]-=1
        return float((normal-z[np.arange(n),y]).sum()+.5*penalty*(v@v)),np.asarray(X.T@p).ravel()+penalty*v
    fit=minimize(fun,np.zeros(k*len(OUTCOMES)),jac=True,method='L-BFGS-B',options={'maxiter':150,'ftol':1e-8})
    if not fit.success:raise RuntimeError('Context offset did not converge: '+str(fit.message))
    return fit.x.reshape(k,len(OUTCOMES))

def loss(L,X,y,B=None):
    z=L if B is None else L+X@B
    return float((logsumexp(z,axis=1)-z[np.arange(len(y)),y]).mean())

class ContextOffset:
    def __init__(self,base,features,offset,venue,meta):
        self.base=base;self.artifact=base.artifact;self.match_format=base.match_format
        self.features={k:i for i,k in enumerate(features)};self.offset=np.asarray(offset)
        self.venue=venue;self.contextual='venue' in self.features
        self.index=dict(base.index)
        if self.contextual:self.index['venue='+venue]=0
        self.meta=meta;self.cache={}
    def require_coverage(self,*args):return self.base.require_coverage(*args)
    def __call__(self,*,batter_id,bowler_id,phase,free_hit=False,**context):
        venue=venue_key(context.get('venue'));n=context.get('innings')
        key=(batter_id,bowler_id,phase,bool(free_hit),venue,n)
        if key in self.cache:return self.cache[key]
        p=self.base(batter_id=batter_id,bowler_id=bowler_id,phase=phase,free_hit=free_hit)
        z=np.log(np.maximum(p,1e-30));keys=['pair|'+batter_id+'|'+bowler_id]
        if venue==self.venue:keys+=['venue','venue_phase|'+phase,'venue_innings|'+str(n)]
        for k in keys:
            if k in self.features:z+=self.offset[self.features[k]]
        if free_hit:z[WICKET]=-np.inf
        p=np.exp(z-logsumexp(z));p.setflags(write=False)
        self.cache[key]=p
        return p

def calibrate(source,draft,evaluated_base,refit_base):
    rows=collect(source,draft)
    boundary=date.fromisoformat(evaluated_base.artifact['train_end'])
    training=[r for r in rows if r[0]<boundary]
    validation=[r for r in rows if r[0]>=boundary and r[0]<date.fromisoformat(evaluated_base.artifact['calibration_end'])]
    test=[r for r in rows if r[0]>=date.fromisoformat(evaluated_base.artifact['calibration_end'])]
    # Do not choose regularization on the later test slice. Evaluate on exact same
    # known-player observations; report scope and excluded rows.
    features=sorted({k for r in training for k in r[-1]})
    X,L,y,tr=design(training,features,evaluated_base)
    V,M,z,va=design(validation,features,evaluated_base)
    H,J,t,te=design(test,features,evaluated_base)
    if min(len(y),len(z),len(t))<100:raise ValueError('Insufficient chronological context calibration observations')
    baseline=loss(M,V,z);test_base=loss(J,H,t);scores=[];best=(baseline,None)
    for pen in (1.,10.,100.,1000.):
        B=fit_offset(X,L,y,pen);v=loss(M,V,z,B);scores.append({'penalty':pen,'validation_log_loss':v})
        if v<best[0]:best=(v,pen)
    selected=best[1];test_loss=test_base
    if selected is not None:
        B=fit_offset(X,L,y,selected);test_loss=loss(J,H,t,B)
    # No automatic promotion when the independent test is worse. Baseline
    # is explicitly reported as such; current venue effects are not forced.
    accepted=selected is not None and test_loss<test_base
    if accepted:
        all_features=sorted({k for r in rows for k in r[-1]})
        A,P,q,used=design(rows,all_features,refit_base)
        B=fit_offset(A,P,q,selected)
    else:
        all_features=[];B=np.zeros((0,len(OUTCOMES)));used=[]
    meta={'status':'CONTEXT_CANDIDATE_REFIT' if accepted else 'BASELINE_RETAINED_AFTER_TEST',
          'training_rows':len(tr),'validation_rows':len(va),'test_rows':len(te),
          'venue_matches':len({r[1] for r in rows if 'venue' in r[-1]}),
          'test_baseline_log_loss':test_base,'test_candidate_log_loss':test_loss,
          'validation_baseline_log_loss':baseline,'validation_candidates':scores,'selected_penalty':selected,
          'context_accepted':accepted,'refit_rows':len(used),'refit_independently_evaluated':False}
    return ContextOffset(refit_base,all_features,B,venue_key(draft['venue']),meta)
