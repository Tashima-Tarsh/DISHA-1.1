"""Contest-specific research; exact supplied roles and credits, uncertain constraints explicit.
Enumerate feasible rosters, generate high-scoring candidates from joint match paths,
and compare them against distinct empirical fields. Never claim global optimality.
"""
import argparse,json,math
from pathlib import Path
import numpy as np
from .delivery import load_model,save_json
from .evidence import load_evidence
from .pre_toss_research import evaluate
from .gl_tail import feasible_rosters,fit_field

def pool_from(draft,report):
    ids=set(next(iter(report['scenarios'].values()))['player_ids'])
    pool=[]
    for line in draft['pool'].splitlines():
        p=line.split(' | ')
        if p[0] in ids:
            pool.append({'id':p[0],'name':p[1],'side':p[2],'role':p[3],'credits':float(p[4]),'ownership':float(p[5]) if p[5] else None,'captain_pct':float(p[6]) if p[6] else None})
    return pool

def field_weights(field,n,rules):
    picks,c,v=field
    w=np.zeros((len(picks),n),np.float32)
    w[np.arange(len(picks))[:,None],picks]=1
    w[np.arange(len(picks)),c]+=rules['captain_multiplier']-1
    w[np.arange(len(picks)),v]+=rules['vice_multiplier']-1
    return w

def cutoffs(samples,field,rank,rules):
    w=field_weights(field,samples.shape[1],rules); n=len(w)
    # Strictly exceed the kth highest competitor score; ties are not credited.
    thresholds=[]
    for start in range(0,len(samples),16):
        s=np.asarray(samples[start:start+16],np.float32)@w.T
        thresholds.extend(np.partition(s,n-rank,axis=1)[:,n-rank].tolist())
    return np.asarray(thresholds,np.float32)

def generate_candidates(rosters,training,top_per_draw=12,*,rules):
    """Each draw searches every feasible roster, with exact best C/VC for that draw."""
    candidates=set()
    for scores in training:
        ps=scores[rosters]
        order=np.argpartition(ps,-2,axis=1)[:,-2:]
        a,b=order[:,0],order[:,1]
        ii=np.arange(len(rosters))
        c=np.where(ps[ii,a]>=ps[ii,b],a,b)
        v=np.where(ps[ii,a]>=ps[ii,b],b,a)
        value=ps.sum(1)+(rules['captain_multiplier']-1)*ps[ii,c]+(rules['vice_multiplier']-1)*ps[ii,v]
        k=min(top_per_draw,len(rosters))
        best=np.argpartition(value,-k)[-k:]
        for j in best:
            candidates.add((tuple(map(int,rosters[j])),int(rosters[j,c[j]]),int(rosters[j,v[j]])))
    return sorted(candidates)

def assess(candidates,groups,holdout=False,*,rules):
    W=np.zeros((len(candidates),22),np.float32)
    for j,(players,c,v) in enumerate(candidates):
        W[j,list(players)]=1;W[j,c]+=rules['captain_multiplier']-1;W[j,v]+=rules['vice_multiplier']-1
    rates=[];means=[]
    for train,threshold,test,test_threshold in groups:
        x,t=(test,test_threshold) if holdout else (train,threshold)
        points=x@W.T
        rates.append((points>t[:,None]+1e-4).mean(0))
        means.append(points.mean(0))
    return np.array(rates),np.array(means)

def run(draft,report,*,contests=None,rules=None):
    if contests is None or rules is None:
        raise ValueError('Explicit fixture-specific contests and rules required')
    if not contests:raise ValueError('At least one contest required')
    pool=pool_from(draft,report);ids=[p['id'] for p in pool]
    if any(p['ownership'] is None or p['captain_pct'] is None for p in pool):raise ValueError('Observed ownership and captain percentages required for field calibration; do not substitute zeros')
    if len(ids)!=22:raise ValueError('22 provisional players required')
    # User confirmed >=1 of every role. 100 credits is a sensitivity profile;
    # all eleven-player combinations here fit 100 if the maximum sum is <=100.
    # Two different side-cap profiles are tested, not represented as verified.
    samples={}
    for side,r in report['scenarios'].items():
        x=np.asarray(r['joint_samples'],np.float32)[:,[r['player_ids'].index(pid) for pid in ids]]
        perm=np.random.default_rng(442+(side=='B')).permutation(len(x))
        samples[side]=(x[perm[:len(x)//2]],x[perm[len(x)//2:]])
    result={'status':'CONDITIONAL_CONTEST_TAIL_RESEARCH','match_id':draft['id'],'draft_sha256':report['draft_sha256'],'model':report['model'],'venue_adjusted':report['venue_adjusted'],'xi_evidence':report['xi_evidence'],'scoring':report['scoring'],'max_possible_credits':sum(sorted([p['credits'] for p in pool],reverse=True)[:11]),'confirmed_role_minimum':1,'unverified_constraints':['exact credit cap','maximum players per side','actual DREM scoring','VC ownership','actual contest lineups'],'contest_results':[]}
    for cap in (rules['max_per_side'],):
        rosters=feasible_rosters(pool,rules)
        # Search candidates on training draws only; holdout never influences candidate selection.
        candidates=generate_candidates(rosters,np.concatenate([v[0] for v in samples.values()]),top_per_draw=12,rules=rules)
        for fee,size,filled,rank in contests:
            field,fit=fit_field(rosters,pool,field_size=size-1,seed=1000+fee+cap)
            groups=[];labels=[]
            for side,(train,test) in samples.items():
                for key,f in field.items():
                    groups.append((train,cutoffs(train,f,rank,rules),test,cutoffs(test,f,rank,rules)))
                    labels.append(side+'/'+key)
            rates,means=assess(candidates,groups,rules=rules)
            worst=rates.min(0)
            best=int(np.lexsort((means.mean(0),rates.mean(0),worst))[-1])
            chosen=candidates[best];v_rates,v_means=assess([chosen],groups,True,rules=rules)
            players,c,v=chosen
            result['contest_results'].append({'fee':fee,'capacity':size,'snapshot_filled':filled,'target_rank':rank,'side_cap_sensitivity':cap,'feasible_rosters':len(rosters),'feasible_c_v_configurations':len(rosters)*110,'candidate_configurations_evaluated':len(candidates),'ownership_rmse':fit['ownership_rmse'],'captain_rmse':fit['captain_rmse'],'players':[dict(pool[i],captain=i==c,vice_captain=i==v) for i in players],'credits':sum(pool[i]['credits'] for i in players),'train_worst_rate':float(worst[best]),'holdout':{label:{'scenarios':len(groups[j][2]),'strict_hits':int(round(v_rates[j,0]*len(groups[j][2]))),'modeled_rate':float(v_rates[j,0]),'mean_partial_score':float(v_means[j,0])} for j,label in enumerate(labels)},'global_optimality_proven':False,'rank_probability_calibrated':False})
    return result

def main():
    p=argparse.ArgumentParser()
    for k in ('draft','model','evidence','output'):p.add_argument('--'+k,required=True)
    p.add_argument('--simulations',type=int,default=1000)
    a=p.parse_args()
    draft=json.loads(Path(a.draft).read_text());draft=draft.get('draft',draft)
    config=json.loads(Path(a.draft).read_text())
    report=evaluate(draft,load_model(a.model),load_evidence(a.evidence),a.simulations)
    out=run(draft,report,contests=config.get('contests'),rules=config.get('rules'));save_json(a.output,out)
    print('CONTEST_RESEARCH '+json.dumps(out,allow_nan=False,separators=(',',':')))
if __name__=='__main__':main()
