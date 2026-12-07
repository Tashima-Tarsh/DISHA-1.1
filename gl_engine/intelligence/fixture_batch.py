"""Run independent fixture jobs from an explicit manifest using reusable prior artifacts.

No hardcoded fixture, no automatic live discovery, no overwrite of historical results.
"""
import argparse,json,re,hashlib
from pathlib import Path
from .delivery import load_model,save_json
from .evidence import load_evidence
from .spell_intelligence import SpellPolicy
from .pre_toss_research import evaluate
from .player_profiles import profile
from .conditional_report import fingerprint

def execute(manifest,output):
    root=Path(output);root.mkdir(parents=True,exist_ok=True)
    fixtures=manifest['fixtures'];models=manifest['models']
    if not isinstance(fixtures,list) or not 1<=len(fixtures)<=50:raise ValueError('1–50 fixture drafts required')
    cache={};results=[];seen=set()
    for job in fixtures:
        draft=json.loads(Path(job['draft_path']).read_text());draft=draft.get('draft',draft)
        mid=draft['id'];fmt='T20' if draft['format']=='IT20' else draft['format'];scope=draft['gender']+'/'+fmt
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,100}',mid) or mid in seen:raise ValueError('Unique valid fixture IDs required')
        seen.add(mid)
        state={'fixture_id':mid,'format':fmt,'gender':draft['gender'],'draft_sha256':fingerprint(draft),'stage':'PRE_MATCH'}
        # Fingerprint includes toss and confirmed XI so distinct stages never overwrite.
        revision=hashlib.sha256(json.dumps(draft,sort_keys=True,separators=(',',':')).encode()).hexdigest()
        target=root/mid/revision;target.mkdir(parents=True,exist_ok=True)
        try:
            if not manifest.get('archive'):raise ValueError('Historical archive required')
            save_json(target/'profiles.json',profile(manifest['archive'],draft))
            state['stage']='PLAYER_EVIDENCE_READY'
            if scope not in models:raise ValueError('No trained model for '+scope)
            if scope not in cache:
                cfg=models[scope]
                cache[scope]=(load_model(cfg['delivery']),load_evidence(cfg['evidence']),SpellPolicy(json.loads(Path(cfg['spell']).read_text())))
            model,evidence,spells=cache[scope]
            sims=job.get('simulations',1000)
            if type(sims)!=int or not 2<=sims<=1000:raise ValueError('Invalid simulation count')
            report=evaluate(draft,model,evidence,sims,spell_policy=spells)
            save_json(target/'forecast.json',report)
            state.update({'stage':'CONDITIONAL_FORECAST_READY','scenario_counts':{k:v['sample_count'] for k,v in report['scenarios'].items()},'xi_evidence':report['xi_evidence'],'forecast_path':str(target/'forecast.json')})
        except (ValueError,KeyError,OSError,RuntimeError) as exc:
            state.update({'stage':'BLOCKED','reason':str(exc)})
        save_json(target/'state.json',state);results.append(state)
    save_json(root/'batch-status.json',results)
    return results

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    print(json.dumps(execute(json.loads(Path(a.manifest).read_text()),a.output),allow_nan=False))
if __name__=='__main__':main()
