"""Learn bowling-over assignments from historical innings, evaluate chronological holdouts.
Exact observed over choice; no inferred pace/spin labels or fabricated workload.
"""
import argparse, collections, hashlib, json, math
from datetime import date
from pathlib import Path
import numpy as np
from .delivery import _documents,_eligible,FORMAT_OVERS,format_phase,save_json

def legal_options(ids,used,last,over,overs):
    cap=overs//5
    left=overs-over-1
    out=[]
    for i in ids:
        if i==last or used.get(i,0)>=cap:continue
        remaining={j:cap-used.get(j,0)-(j==i) for j in ids}
        capacity=sum(min(r,left//2 if j==i else (left+1)//2) for j,r in remaining.items())
        if capacity>=left:out.append(i)
    return out

def key(phase,wickets,gap):
    return f'{phase}|{min(3,wickets//3)}|{"RETURN" if gap==2 else "OTHER"}'

def state_counts():
    return {'total':0,'appearances':0,'phase':{},'state':{},'opening':0}

class SpellPolicy:
    def __init__(self,artifact):
        self.data=artifact
        if artifact.get('version')!='spell-policy-v1' or artifact['format'] not in FORMAT_OVERS:raise ValueError('Invalid spell artifact')
        self.overs=FORMAT_OVERS[artifact['format']]
    def probs(self,ids,used,last,over,wickets,last_over):
        options=legal_options(ids,used,last,over,self.overs)
        if not options:raise ValueError('No legal bowling continuation')
        phase=format_phase(over,self.data['format'])
        weights=[]
        for pid in options:
            p=self.data['players'].get(pid)
            if p is None or p['total']<=0:raise ValueError('No observed spell evidence: '+pid)
            # Hierarchical shrinkage: observed workload -> phase -> wicket state / return spell.
            # Pseudocounts are explicit, not observations.
            overall=p['total']
            pp=(p['phase'].get(phase,0)+1)/(overall+3)
            state=p['state'].get(key(phase,wickets,over-last_over.get(pid,-999)),0)
            phase_count=p['phase'].get(phase,0)
            conditional=(state+4*pp)/(phase_count+4)
            weight=(overall/max(1,p.get('appearances',1)))*pp*conditional
            if over<2:weight*= (p['opening']+1)/(overall+2)
            weights.append(weight)
        w=np.asarray(weights,float);w/=w.sum()
        return options,w
    def choose(self,ids,used,last,over,wickets,last_over,rng):
        options,p=self.probs(ids,used,last,over,wickets,last_over)
        return str(rng.choice(options,p=p))

def innings_rows(doc,fmt):
    info=doc['info'];people=info['registry']['people'];squads=info.get('players',{})
    for inn in doc['innings']:
        if inn.get('super_over'):continue
        opposite=[people[n] for team,ns in squads.items() if team!=inn['team'] for n in ns if n in people]
        if len(opposite) not in (11,12) or len(set(opposite))!=len(opposite):continue
        used={};last=None;last_over={};wickets=0
        for ov in inn['overs']:
            o=ov['over'];ds=ov['deliveries']
            if not ds or o>=FORMAT_OVERS[fmt]:break
            pid=people[ds[0]['bowler']]
            if any(people[r['bowler']]!=pid for r in ds):break
            if pid not in opposite or pid==last:break
            yield opposite,pid,dict(used),last,o,wickets,dict(last_over)
            used[pid]=used.get(pid,0)+1;last=pid;last_over[pid]=o
            wickets+=sum(w['kind'] not in ('retired hurt','retired not out') for r in ds for w in r.get('wickets',[]))

def fit(source,gender,fmt,cutoff,refit_before=None):
    cutoff=date.fromisoformat(cutoff)
    if refit_before is not None:
        refit_before=date.fromisoformat(refit_before)
        if refit_before<=cutoff:raise ValueError('Refit boundary must follow evaluation cutoff')
    players={};heldout=[];matches=0;latest=None;digest=hashlib.sha256()
    for mid,raw in _documents(source):
        doc=json.loads(raw);info=doc.get('info',{})
        if not _eligible(info,gender,fmt):continue
        d=max(date.fromisoformat(x) for x in info['dates'])
        if refit_before is not None and d>=refit_before:continue
        if d>=cutoff:
            heldout.append((mid,raw));continue
        matches+=1;latest=max(latest,d) if latest else d;digest.update(mid.encode()+b'\0'+hashlib.sha256(raw).digest())
        for ids,pid,used,last,o,w,history in innings_rows(doc,fmt):
            if o==0:
                for member in ids:players.setdefault(member,state_counts())['appearances']+=1
            p=players.setdefault(pid,state_counts());p['total']+=1
            phase=format_phase(o,fmt);p['phase'][phase]=p['phase'].get(phase,0)+1
            k=key(phase,w,o-history.get(pid,-999));p['state'][k]=p['state'].get(k,0)+1
            p['opening']+=int(o<2)
    if not matches:raise ValueError('No historical '+fmt+' matches for '+gender)
    artifact={'version':'spell-policy-v1','workload_normalized_by_appearance':True,'format':fmt,'gender':gender,'as_of':latest.isoformat(),'archive_sha256':digest.hexdigest(),'matches':matches,'players':players,'smoothing':'phase Laplace 1; state shrinkage 4; opening Beta 1,1; workload per observed XI innings'}
    policy=SpellPolicy(artifact);loss=[];baseline=[];skipped=0;by_phase=collections.defaultdict(list)
    for mid,raw in heldout:
        doc=json.loads(raw)
        for ids,pid,used,last,o,w,h in innings_rows(doc,fmt):
            # Actual XI known, restrict only to bowlers with training history.
            covered=[i for i in ids if players.get(i,{}).get('total',0)>0]
            if len(covered)<5 or pid not in covered:skipped+=1;continue
            try:options,p=policy.probs(covered,used,last,o,w,h)
            except ValueError:skipped+=1;continue
            if pid not in options:skipped+=1;continue
            z=-math.log(max(float(p[options.index(pid)]),1e-15))
            b=math.log(len(options));loss.append(z);baseline.append(b);by_phase[format_phase(o,fmt)].append(z)
    artifact['evaluation']={'heldout_matches':len(heldout),'evaluated_overs':len(loss),'excluded_overs':skipped,'log_loss':float(np.mean(loss)) if loss else None,'uniform_legal_baseline':float(np.mean(baseline)) if baseline else None,'phase_log_loss':{k:float(np.mean(v)) for k,v in by_phase.items()},'cutoff':cutoff.isoformat()}
    if refit_before is not None:
        # Preserve independent pre-refit metrics; update counts only after evaluating.
        for mid,raw in heldout:
            doc=json.loads(raw);d=max(date.fromisoformat(x) for x in doc['info']['dates'])
            matches+=1;latest=max(latest,d);digest.update(mid.encode()+b'\0'+hashlib.sha256(raw).digest())
            for ids,pid,used,last,o,w,history in innings_rows(doc,fmt):
                if o==0:
                    for member in ids:players.setdefault(member,state_counts())['appearances']+=1
                p=players.setdefault(pid,state_counts());p['total']+=1
                phase=format_phase(o,fmt);p['phase'][phase]=p['phase'].get(phase,0)+1
                k=key(phase,w,o-history.get(pid,-999));p['state'][k]=p['state'].get(k,0)+1
                p['opening']+=int(o<2)
        artifact.update({'as_of':latest.isoformat(),'archive_sha256':digest.hexdigest(),'matches':matches,'fit_scope':'ALL_PRIOR_REFIT','evaluation_scope':'PRE_REFIT_CHRONOLOGICAL'})
    return artifact

def main():
    p=argparse.ArgumentParser();p.add_argument('--source',required=True);p.add_argument('--gender',required=True);p.add_argument('--format',required=True);p.add_argument('--cutoff',required=True);p.add_argument('--output',required=True);p.add_argument('--refit-before');a=p.parse_args()
    out=fit(a.source,a.gender,a.format,a.cutoff,a.refit_before);save_json(a.output,out)
    print(json.dumps({k:v for k,v in out.items() if k!='players'},allow_nan=False))
if __name__=='__main__':main()
