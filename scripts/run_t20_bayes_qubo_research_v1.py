import json, math, time, hashlib, itertools, os
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.stats import t
ROOT=Path(os.environ['DISHA_T20_CALIBRATION_OUTPUT'])
OUT=Path(os.environ['DISHA_T20_BAYES_OUTPUT'])
OUT.mkdir(exist_ok=True)
# Discounted, weak-prior normal inverse gamma state. Each match contributes one
# effective likelihood unit per group to avoid assuming 22 independent players.
class DLM:
 def __init__(self,sigma,discount=.98):
  self.k=2.;self.m=0.;self.a=3.;self.b=2*sigma**2;self.d=discount
 def update(self,e):
  e=np.asarray(e,float);n=1.;k=self.k*self.d
  m=e.mean();v=np.mean((e-m)**2)
  self.b=self.b*self.d+.5*v+.5*k/(k+n)*(m-self.m)**2
  self.a=1+((self.a-1)*self.d)+.5*n
  self.m=(k*self.m+n*m)/(k+n);self.k=k+n
 def prediction(self):
  s=math.sqrt(self.b*(self.k+1)/(self.a*self.k));q=t.ppf(.9,2*self.a)*s
  return self.m,q
 def export(self): return dict(kappa=self.k,mean=self.m,alpha=self.a,beta=self.b,discount=self.d)
def groups(r,key):
 if key=='players':return np.asarray(r['roles'])
 return np.asarray(['innings_1','innings_2'])
def metric(mu,lo,hi,y):
 return [float(np.mean(abs(mu-y))),float(np.mean((y>=lo)&(y<=hi))),float(np.mean(hi-lo)),float(np.mean(hi-lo+10*np.maximum(lo-y,0)+10*np.maximum(y-hi,0)))]
def eval_model(rows,key):
 sigma={'players':35,'team_totals':30,'wickets':2.5}[key]
 model=defaultdict(lambda:DLM(sigma))
 train_n=test_n=0;out=[];states=None
 # Calibration is frozen before holdout, not tuned using test.
 for r in sorted(rows,key=lambda z:(z['date'],z['match_id'])):
  sims=np.asarray(r[key],float);y=np.asarray(r['actual_'+key],float);mu=sims.mean(0);g=groups(r,key)
  if r['split']!='test':
   for k in set(g):model[k].update((y-mu)[g==k])
   train_n+=1
  else:
   vals=np.asarray([model[k].prediction() for k in g]);cm=mu+vals[:,0];lo=cm-vals[:,1];hi=cm+vals[:,1]
   if key=='team_totals':cm=np.maximum(cm,0);lo=np.maximum(lo,0);hi=np.maximum(hi,0)
   if key=='wickets':cm=np.clip(cm,0,10);lo=np.clip(lo,0,10);hi=np.clip(hi,0,10)
   raw=metric(mu,np.quantile(sims,.1,axis=0),np.quantile(sims,.9,axis=0),y);bayes=metric(cm,lo,hi,y)
   out.append({'match_id':r['match_id'],'date':r['date'],'league':r['league'],'raw':raw,'bayes':bayes});test_n+=1
 names=['mae','coverage_80','mean_interval_width','interval_score']
 return {'train_matches':train_n,'test_matches':test_n,'raw':dict(zip(names,np.mean([z['raw'] for z in out],axis=0).tolist())),'bayes':dict(zip(names,np.mean([z['bayes'] for z in out],axis=0).tolist())),'states':{str(k):v.export() for k,v in model.items()},'rows':out}
# QUBO: E(x)=-mu.x+lambda*x'Cov*x, fixed sum(x)=11 ( equivalent to cardinality penalty on feasible set).
# Risk aversion is a fixed experimental choice, not a contest rank maximizer.
LAMBDA=.002
def objective(x,mu,cov):
 return float(mu@x-LAMBDA*x@cov@x)
def anneal(mu,cov,seed):
 rng=np.random.default_rng(seed);best=None;bestv=-float('inf')
 for chain in range(12):
  idx=rng.choice(22,11,replace=False);x=np.zeros(22);x[idx]=1;v=objective(x,mu,cov)
  for step in range(400):
   a=rng.choice(np.flatnonzero(x));b=rng.choice(np.flatnonzero(1-x));x[a]=0;x[b]=1
   nv=objective(x,mu,cov);temp=8*.02**(step/399)
   if nv>=v or rng.random()<math.exp(max(-700,(nv-v)/temp)):v=nv
   else:x[a]=1;x[b]=0
   if v>bestv:best=x.copy();bestv=v
 return best,bestv
def exact(X,mu,cov):
 vals=X@mu-LAMBDA*np.einsum('ij,ij->i',X@cov,X)
 j=int(vals.argmax());return X[j].astype(float),float(vals[j])
def cvc(x,mu,cov):
 ids=np.flatnonzero(x);best=(-1e100,None,None)
 for c,v in itertools.permutations(ids,2):
  y=x.copy();y[c]+=1;y[v]+=.5
  score=objective(y,mu,cov)
  if score>best[0]:best=(score,int(c),int(v))
 return best
def run():
 rows={g:[json.loads(l) for l in (ROOT/(g+'-rows.jsonl')).read_text().splitlines()] for g in ('male','female')}
 report={'run':'t20-bayes-quantum-inspired-20261221-v1','source_run':str(ROOT),'source_sha256':{g:hashlib.sha256((ROOT/(g+'-rows.jsonl')).read_bytes()).hexdigest() for g in rows},'method':'discounted NIG residual state, match-block likelihood; fixed discount .98; original implementation inspired by public mathematical principles rather than book text','research_only':True,'previously_exposed_holdout':True,'actual_contest_rank_calibration':False,'quantum_hardware_run':False,'source_books':['Nate Silver, The Signal and the Noise','West and Harrison, Bayesian Forecasting and Dynamic Models (1997)','Combarro and Gonzalez-Castillo, A Practical Guide to Quantum Machine Learning and Quantum Optimization','Nannicini, Quantum Algorithms for Optimizers'],'bayes':{},'optimization':[]}
 for g,rr in rows.items():
  report['bayes'][g]={k:eval_model(rr,k) for k in ('team_totals','wickets','players')}
  print('BAYES',g,json.dumps({k:{m:v[m] for m in ('train_matches','test_matches','raw','bayes')} for k,v in report['bayes'][g].items()}),flush=True)
 # enumerate only feasible cardinality, no platform credits or role eligibility assumed
 n=math.comb(22,11); C=np.fromiter((i for comb in itertools.combinations(range(22),11) for i in comb),dtype=np.uint8,count=n*11).reshape(n,11)
 X=np.zeros((n,22),dtype=np.float32);X[np.arange(n)[:,None],C]=1
 print('EXACT_CANDIDATES',n,flush=True)
 del C
 for g,rr in rows.items():
  test=sorted([r for r in rr if r['split']=='test'],key=lambda z:hashlib.sha256(('qubo-v1:'+z['match_id']).encode()).hexdigest())
  st=report['bayes'][g]['players']['states']
  for j,r in enumerate(test):
   a=np.asarray(r['players'],float);mu=a.mean(0)+np.asarray([st[k]['mean'] for k in r['roles']]);cov=np.cov(a,rowvar=False);raw=a.mean(0)
   start=time.monotonic();x,v=anneal(mu,cov,int(r['seed']));anneal_s=time.monotonic()-start
   baseline=np.zeros(22);baseline[np.argsort(raw)[-11:]]=1
   b=objective(baseline,mu,cov);c,vv=cvc(x,mu,cov)[1:];actual=np.asarray(r['actual_players'])
   item={'gender':g,'match_id':r['match_id'],'date':r['date'],'league':r['league'],'anneal_objective':v,'baseline_objective':b,'anneal_seconds':anneal_s,'anneal_players':[r['player_ids'][i] for i in np.flatnonzero(x)],'captain_id':r['player_ids'][c],'vice_captain_id':r['player_ids'][vv],'actual_reconstructed_unmultiplied':float(actual@x),'baseline_actual_reconstructed_unmultiplied':float(actual@baseline)}
   if j<5:
    start=time.monotonic();ex,ev=exact(X,mu.astype(np.float32),cov.astype(np.float32));item.update(exact_objective=ev,exact_seconds=time.monotonic()-start,exact_gap=max(0.,ev-v),exact_candidates=n)
   report['optimization'].append(item)
   print('QUBO',g,j+1,r['match_id'],item.get('exact_gap'),flush=True)
 report['optimization_summary']={'matches':len(report['optimization']),'exact_cases':sum('exact_gap' in z for z in report['optimization']),'mean_gap':float(np.mean([z['exact_gap'] for z in report['optimization'] if 'exact_gap' in z])),'optimal_within_0.01':sum(z.get('exact_gap',float('inf'))<.01 for z in report['optimization']),'mean_objective_delta_vs_top_mean':float(np.mean([z['anneal_objective']-z['baseline_objective'] for z in report['optimization']])),'mean_actual_unmultiplied_delta':float(np.mean([z['actual_reconstructed_unmultiplied']-z['baseline_actual_reconstructed_unmultiplied'] for z in report['optimization']]))}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2,allow_nan=False))
 print('COMPLETE',json.dumps(report['optimization_summary']),flush=True)
if __name__=='__main__':run()
