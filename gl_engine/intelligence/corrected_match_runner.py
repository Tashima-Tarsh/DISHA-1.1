"""Run match-specific validated context and corrected bowling policy without full model retraining."""
import argparse,json
from pathlib import Path
from .delivery import load_model,save_json
from .evidence import load_evidence
from .spell_intelligence import SpellPolicy,fit
from .context_offsets import calibrate
from .pre_toss_research import evaluate
from .contest_tail_runner import run

def main():
    p=argparse.ArgumentParser()
    for k in ('archive','draft','evaluated-model','refit-model','evidence','output','spell-output'):p.add_argument('--'+k,required=True)
    p.add_argument('--simulations',type=int,default=1000);a=p.parse_args()
    config=json.loads(Path(a.draft).read_text());draft=config.get('draft',config)
    if not config.get('contests') or not config.get('rules'):raise ValueError('Explicit fixture-specific contests and rules required')
    model=calibrate(a.archive,draft,load_model(a.evaluated_model),load_model(a.refit_model))
    print('CONTEXT_EVALUATION '+json.dumps(model.meta,allow_nan=False),flush=True)
    spell=fit(a.archive,draft['gender'],draft['format'],'2025-01-01',draft['date'])
    save_json(a.spell_output,spell)
    print('SPELL_EVALUATION '+json.dumps(spell['evaluation'],allow_nan=False),flush=True)
    report=evaluate(draft,model,load_evidence(a.evidence),a.simulations,spell_policy=SpellPolicy(spell))
    out=run(draft,report,contests=config['contests'],rules=config['rules'])
    out.update({'context_evaluation':model.meta,'spell_policy_included':True,'spell_evaluation':spell['evaluation'],'rank_probability_calibrated':False,'contest_rules_verified':False,'scenario_players':{k:v['players'] for k,v in report['scenarios'].items()},'script_summary':{k:sorted(v['scripts'],key=lambda x:x['frequency'],reverse=True)[:30] for k,v in report['scenarios'].items()}})
    save_json(a.output,out)
    print('CORRECTED_CONTEST_RESEARCH '+json.dumps({k:v for k,v in out.items() if k not in ('scenario_players','script_summary')},allow_nan=False,separators=(',',':')),flush=True)
if __name__=='__main__':main()
