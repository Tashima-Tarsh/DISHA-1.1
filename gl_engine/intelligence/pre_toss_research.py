"""Run conditional pre-toss research using the supplied previous XI, never attest current XI."""
import argparse,json
from pathlib import Path
from datetime import date
import numpy as np
from .delivery import load_model, save_json, venue_key
from .evidence import load_evidence
from .pipeline import research_match,model_metadata

def evaluate(draft,model,evidence,n_sims=1000,seed=42,spell_policy=None):
    if draft['format']!=model.match_format or draft['gender']!=model.artifact['gender'] or evidence.match_format!=model.match_format or evidence.data['gender']!=draft['gender']:
        raise ValueError('Format/gender mismatch')
    if 'as_of' in model.artifact and date.fromisoformat(draft['date'])<=date.fromisoformat(model.artifact['as_of']):raise ValueError('Fixture cutoff must follow model archive')
    evidence.require_prior(date.fromisoformat(draft['date']))
    if spell_policy is not None:
        if spell_policy.data['format']!=draft['format'] or spell_policy.data['gender']!=draft['gender'] or date.fromisoformat(spell_policy.data['as_of'])>=date.fromisoformat(draft['date']):raise ValueError('Spell model scope mismatch')
    rows=[line.split(' | ') for line in draft['pool'].splitlines() if line.strip()]
    if any(len(p)!=10 for p in rows):raise ValueError('Structured ten-field squad required')
    confirmed=draft.get('attested') is True and draft.get('batFirst') in ('A','B')
    current=set(draft.get('xi',[]))
    sides=[[{'id':p[0],'name':p[1]} for p in rows if p[2]==s and (p[0] in current if confirmed else p[9]=='yes')] for s in ('A','B')]
    if any(len(side)!=11 for side in sides) or len({p['id'] for side in sides for p in side})!=22:raise ValueError('Two distinct previous-match XIs required')
    attacks=[];opps=[]
    for side in sides:
        ids=[p['id'] for p in side]
        if not set(ids)<=set(evidence.data['players']):raise ValueError('Missing canonical archive identity')
        logits,weights=evidence.opportunities(ids,ids,all_observed_innings=True)
        selected=[i for i,w in enumerate(weights) if w>0]
        if len(selected)<5:raise ValueError('Insufficient observed bowling workload')
        attacks.append([side[i] for i in selected]);opps.append({'batting_logits':logits,'bowling_weights':weights[selected].tolist()})
    model.require_coverage([p['id'] for side in sides for p in side],[p['id'] for a in attacks for p in a])
    venue=draft.get('venue','')
    if model.contextual and not isinstance(model.index, dict):raise ValueError('Contextual model requires a feature index')
    if model.contextual and 'venue='+venue_key(venue) not in model.index:raise ValueError('No exact learned venue feature for supplied venue')
    out={}
    for first in ((0 if draft['batFirst']=='A' else 1,) if confirmed else (0,1)):
        second=1-first
        result=research_match(sides[first],sides[second],delivery_model=model,bowling_attack_a=attacks[first],bowling_attack_b=attacks[second],n_sims=n_sims,seed=seed+first,opportunities={'A':opps[first],'B':opps[second]},match_format=model.match_format,venue=venue,spell_policy=spell_policy)
        byid={p['id']:p for side in sides for p in side}
        samples=result['samples']
        from .contingency import summarize
        scripts=summarize(result['traces'],samples,result['player_ids'],model.match_format)
        credits={p[0]:float(p[4]) for p in rows if p[4]}
        out['A' if first==0 else 'B']={'player_ids':result['player_ids'],'sample_count':int(samples.shape[0]),'players':[{'id':pid,'name':byid[pid]['name'],'mean':float(samples[:,i].mean()),'p10':float(np.quantile(samples[:,i],.1)),'median':float(np.quantile(samples[:,i],.5)),'p90':float(np.quantile(samples[:,i],.9)),'monte_carlo_se':float(samples[:,i].std(ddof=1)/np.sqrt(n_sims)),'points_per_credit':float(samples[:,i].mean()/credits[pid]) if pid in credits else None,'p10_per_credit':float(np.quantile(samples[:,i],.1)/credits[pid]) if pid in credits else None} for i,pid in enumerate(result['player_ids'])],'covariance':result['covariance'].tolist(),'coverage':result['coverage'],'joint_samples':samples.tolist(),'scripts':scripts}
    from .conditional_report import fingerprint
    return {'draft_sha256':fingerprint(draft),'status':'CONDITIONAL_PRE_TOSS_MODEL_RESEARCH','match_id':draft['id'],'match_date':draft['date'],'format':draft['format'],'gender':draft['gender'],'source':draft['source'],'model':{**model_metadata(model),'fit_scope':model.artifact.get('fit_scope'),'evaluation_scope':model.artifact.get('evaluation_scope'),'candidate_evaluation':model.artifact.get('test'),'candidate_baseline':model.artifact.get('frequency_baseline')},'xi_evidence':'CALLER_CONFIRMED_XI_AND_TOSS' if confirmed else 'PREVIOUS_XI_NOT_CURRENT_CONFIRMED_XI','workload_evidence':'OBSERVED_ALL_INNINGS_INCLUDING_TRUNCATED_INNINGS','scoring':'EXISTING_DATED_DREAM11_PARTIAL_SCORER_NOT_DREM_VERIFIED','scenario_weights':None,'spell_policy':None if spell_policy is None else {k:v for k,v in spell_policy.data.items() if k!='players'},'context_evaluation':getattr(model,'meta',None),'venue_adjusted':model.contextual,'venue_feature':venue_key(venue) if model.contextual else None,'contest_rank_optimized':False,'fielding_modeled':False,'seed':seed,'scenarios':out}

def main():
    p=argparse.ArgumentParser()
    for k in ('draft','model','evidence','output'):p.add_argument('--'+k,required=True)
    p.add_argument('--simulations',type=int,default=1000)
    a=p.parse_args()
    if not 2<=a.simulations<=100000:raise ValueError('2–100000 simulations required')
    draft=json.loads(Path(a.draft).read_text())
    draft=draft.get('draft',draft)
    report=evaluate(draft,load_model(a.model),load_evidence(a.evidence),a.simulations)
    save_json(a.output,report)
    print(json.dumps({'status':report['status'],'match_id':report['match_id'],'scenario_counts':{k:v['sample_count'] for k,v in report['scenarios'].items()}},allow_nan=False))
if __name__=='__main__':main()
