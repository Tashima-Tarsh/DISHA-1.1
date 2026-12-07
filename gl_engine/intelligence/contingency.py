"""Derive conditional script frequencies and player impact from actual simulated paths."""
import numpy as np
from .delivery import FORMAT_PHASES,FORMAT_OVERS
def summarize(traces,samples,ids,fmt):
    x=np.asarray(samples,float)
    if len(traces)!=len(x) or x.shape[1]!=len(ids):raise ValueError('Trace/sample mismatch')
    pp,death=FORMAT_PHASES[fmt];events={}
    def record(label,idx):
        events.setdefault(label,[]).append(idx)
    for i,(a,b) in enumerate(traces):
        for label,r in (('FIRST',a),('CHASE',b)):
            early=sum(d[0]<pp for d in r['dismissals'])
            if early>=2:record(label+'_POWERPLAY_COLLAPSE',i)
            if early==0:record(label+'_POWERPLAY_NO_WICKET',i)
            if r['wickets']==10:record(label+'_ALL_OUT',i)
            if r['legal_balls']<=6*death:record(label+'_ENDS_BEFORE_DEATH',i)
            for over,bowler,batter,w in r['bowling_overs']:
                if over<2:record(label+'_OPENING_BOWLER_'+bowler,i)
            for over,ball,batter,bowler,runs in r['dismissals']:
                if over<pp:record(label+'_EARLY_WICKET_'+bowler+'_VS_'+batter,i)
        if b['runs']>=b['target']:record('CHASE_SUCCESS',i)
        else:record('CHASE_NOT_WON',i)
    report=[]
    overall=x.mean(0)
    for event,indices in sorted(events.items()):
        indices=sorted(set(indices));subset=x[indices];mean=subset.mean(0)
        report.append({'event':event,'count':len(indices),'frequency':len(indices)/len(x),'conditional_player_mean':{pid:float(v) for pid,v in zip(ids,mean)},'delta_from_unconditional':{pid:float(v) for pid,v in zip(ids,mean-overall)},'small_sample':len(indices)<30})
    return report
