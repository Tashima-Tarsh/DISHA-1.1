import json,hashlib,itertools,math,os
from pathlib import Path
import numpy as np
ROOT=Path(os.environ['DISHA_T20_CALIBRATION_OUTPUT'])
D=Path(os.environ['DISHA_T20_BAYES_OUTPUT'])
D.mkdir(parents=True,exist_ok=True)
# Independent 8-qubit QAOA statevector benchmark. Fixed 7 of 11, choose 4 of 8.
states=np.arange(256); bits=((states[:,None]>>np.arange(8))&1).astype(float)
valid=bits.sum(1)==4
def mixer(psi,b):
 psi=psi.copy(); co=np.cos(b);si=-1j*np.sin(b)
 for k in range(8):
  i=states[(states&(1<<k))==0];j=i+(1<<k);a=psi[i].copy();d=psi[j].copy();psi[i]=co*a+si*d;psi[j]=si*a+co*d
 return psi
out=[]
for g in ('male','female'):
 rr=[json.loads(l) for l in (ROOT/(g+'-rows.jsonl')).read_text().splitlines()]
 test=sorted([r for r in rr if r['split']=='test'],key=lambda z:hashlib.sha256(('qaoa-v1:'+z['match_id']).encode()).hexdigest())[:5]
 for r in test:
  sims=np.asarray(r['players'],float);mu=sims.mean(0);cov=np.cov(sims,rowvar=False);order=np.argsort(-mu);fixed=order[:7];cand=order[7:15]
  x=np.zeros((256,22));x[:,fixed]=1;x[:,cand]=bits
  score=x@mu-.002*np.einsum('ij,ij->i',x@cov,x)
  # Cardinality penalty guarantees infeasible states cannot outrank best feasible.
  penalty=2*(np.ptp(score)+1)
  E=-score+penalty*(bits.sum(1)-4)**2;E=(E-E.min())/(np.std(E)+1e-9)
  best=None
  for gamma in np.linspace(0,2*np.pi,17):
   z=np.exp(-1j*gamma*E)/16
   for beta in np.linspace(0,np.pi/2,17):
    p=abs(mixer(z,beta))**2;value=float(p@E)
    if best is None or value<best[0]:best=(value,float(gamma),float(beta),p)
  p=best[3];p/=p.sum();optimal=float(score[valid].max());opt=valid & np.isclose(score,optimal,rtol=0,atol=1e-8)
  rng=np.random.default_rng(int(r['seed']));sample=rng.choice(256,4096,p=p);feasible=sample[valid[sample]]
  entry={'gender':g,'match_id':r['match_id'],'qubits':8,'depth_p':1,'feasible_combinations':int(valid.sum()),'gamma':best[1],'beta':best[2],'feasible_probability':float(p[valid].sum()),'optimal_probability':float(p[opt].sum()),'sampled_optimum':bool(np.any(opt[sample])),'exact_objective':optimal,'best_sampled_feasible_objective':float(score[feasible].max()) if len(feasible) else None,'norm_error':abs(float(p.sum())-1)}
  out.append(entry)
report={'status':'CLASSICAL_STATEVECTOR_QAOA_EMULATION_NOT_QUANTUM_HARDWARE','scope':'8-qubit reduced fixed-cardinality instances; no fantasy platform credit/role constraints; no actual rank or quantum advantage claims','cases':out,'summary':{'cases':len(out),'mean_feasible_probability':float(np.mean([r['feasible_probability'] for r in out])),'mean_optimal_probability':float(np.mean([r['optimal_probability'] for r in out])),'sampled_exact_optima':sum(r['sampled_optimum'] for r in out)}}
(D/'qaoa-report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
print(json.dumps(report['summary']))
