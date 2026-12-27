"""Explicitly reference-only pre-toss tail research, not a DREM-verified lineup."""
import argparse,json
from pathlib import Path
from .delivery import load_model,save_json
from .evidence import load_evidence
from .pre_toss_research import evaluate
from .gl_tail import solve_tail

HERO11_REFERENCE={'credit_budget':100,'max_per_side':7,'role_limits':{'WK':[1,4],'BAT':[1,8],'AR':[1,8],'BOWL':[1,8]},'captain_multiplier':2,'vice_multiplier':1.5,'source':'Hero11 flexible T20 GL roster limits (supports 1-2-5-3, 1-2-3-5, 1-2-4-4 Rank-1 formations)'}
ICC_REFERENCE={'credit_budget':100,'max_per_side':7,'role_limits':{'WK':[1,1],'BAT':[3,5],'AR':[1,3],'BOWL':[3,5]},'captain_multiplier':2,'vice_multiplier':1.5,'source':'ICC Dream11 Daily Fantasy Challenge roster rules, 2019-05-16; reference only, NOT DREM: https://www.icc-cricket.com/news/a-guide-to-icc-dream11-daily-fantasy-challenge ; https://www.icc-cricket.com/news/all-you-need-to-know-about-icc-dream11-daily-fantasy-challenge'}

def run(draft,model,evidence,*,simulations=1000,field_size=50000,time_limit=90,platform="icc"):
    references={"hero11":HERO11_REFERENCE,"icc":ICC_REFERENCE}
    if platform not in references:raise ValueError("Unknown reference platform")
    report=evaluate(draft,model,evidence,simulations)
    scenarios=report['scenarios']
    side=draft.get('batFirst')
    if side not in scenarios and len(scenarios)!=1:raise ValueError('Confirmed or single joint-match scenario required')
    selected=set(scenarios[side if side in scenarios else next(iter(scenarios))]['player_ids'])
    pool=[]
    for line in draft['pool'].splitlines():
        p=line.split(' | ')
        if p[0] not in selected:continue
        pool.append({'id':p[0],'name':p[1],'side':p[2],'role':p[3],'credits':float(p[4]),'ownership':float(p[5]),'captain_pct':float(p[6])})
    result=solve_tail(report['scenarios'],pool,references[platform],field_size=field_size,time_limit=time_limit)
    result.update({"reference_platform":platform,'match_id':draft['id'],'draft_sha256':report['draft_sha256'],'scoring':report['scoring'],'xi_evidence':report['xi_evidence'],'venue_adjusted':report['venue_adjusted'],'contest_rules_verified':False,'model':report['model']})
    return result

def main():
    p=argparse.ArgumentParser()
    for k in ('draft','model','evidence','output'):p.add_argument('--'+k,required=True)
    p.add_argument('--simulations',type=int,default=1000)
    p.add_argument('--field-size',type=int,default=50000)
    p.add_argument('--time-limit',type=int,default=90)
    p.add_argument('--platform',choices=('icc','hero11'),default='icc')
    a=p.parse_args()
    if not 200<=a.simulations<=100000:raise ValueError('200Ã¢â‚¬â€œ100000 joint simulations per batting-first scenario required')
    d=json.loads(Path(a.draft).read_text());d=d.get('draft',d)
    out=run(d,load_model(a.model),load_evidence(a.evidence),simulations=a.simulations,field_size=a.field_size,time_limit=a.time_limit,platform=a.platform)
    save_json(a.output,out)
    print(json.dumps({k:out[k] for k in ('status','objective','credits','field_fit','validation','solver_status','solver_gap','proven_optimal','rank_probability_calibrated','contest_rules_verified')},allow_nan=False))
if __name__=='__main__':main()
