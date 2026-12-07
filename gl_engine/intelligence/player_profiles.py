"""Exact squad-scoped historical evidence extracted from the same licensed archive."""
import collections
from datetime import date
from .delivery import _documents,_eligible,format_phase,venue_key,CREDITED

def metrics():
    return {'balls_faced':0,'runs':0,'dismissals':0,'balls_bowled':0,'conceded':0,'wickets':0}
def profile(source,draft):
    cutoff=date.fromisoformat(draft['date']);fmt='T20' if draft['format']=='IT20' else draft['format'];gender=draft['gender']
    pool=[p.split(' | ') for p in draft['pool'].splitlines() if p.strip()]
    if any(len(p)!=10 for p in pool) or len({p[0] for p in pool})!=len(pool):raise ValueError('Canonical unique squad required')
    ids={p[0]:p for p in pool};venue=venue_key(draft.get('venue'))
    player={pid:{'id':pid,'name':p[1],'side':p[2],'role':p[3],'credits':float(p[4]) if p[4] else None,'ownership':float(p[5]) if p[5] else None,'captain_pct':float(p[6]) if p[6] else None,'career':metrics(),'venue':metrics(),'opposition':metrics(),'phase':{},'matches':[]} for pid,p in ids.items()}
    pairs={};venue_totals=[];head_to_head=collections.Counter()
    for mid,raw in _documents(source):
        import json
        doc=json.loads(raw);info=doc.get('info',{})
        if not _eligible(info,gender,fmt) or max(date.fromisoformat(x) for x in info['dates'])>=cutoff:continue
        people=info['registry']['people'];teams=info.get('teams',[]);match_venue=venue_key(info.get('venue'))==venue and bool(venue)
        if set(teams)=={draft['teamA'],draft['teamB']}:
            head_to_head[info.get('outcome',{}).get('winner','NO_WINNER')]+=1
        matchdate=max(info['dates']);seen={pid:metrics() for pid in ids if pid in {people[n] for ns in info.get('players',{}).values() for n in ns if n in people}}
        for j,inn in enumerate(doc['innings']):
            if inn.get('super_over'):continue
            runs_total=0
            opp=[t for t in teams if t!=inn['team']]
            for over in inn['overs']:
                phase=format_phase(over['over'],fmt)
                for row in over['deliveries']:
                    bat,bowl=people[row['batter']],people[row['bowler']]
                    extra=row.get('extras',{});legal=int('wides' not in extra and 'noballs' not in extra)
                    bf=int('wides' not in extra);runs=row['runs']['batter'];total=row['runs']['total'];runs_total+=total
                    wicket=sum(w['kind'] in CREDITED for w in row.get('wickets',[]))
                    dismissed={people[w['player_out']] for w in row.get('wickets',[]) if w['kind'] not in ('retired hurt','retired not out')}
                    conceded=total-extra.get('byes',0)-extra.get('legbyes',0)-extra.get('penalty',0)
                    for pid,delta,opponent in ((bat,{'balls_faced':bf,'runs':runs},opp[0] if len(opp)==1 else ''),(bowl,{'balls_bowled':legal,'conceded':conceded,'wickets':wicket},inn['team'])):
                        if pid not in ids:continue
                        r=player[pid];expected=draft['teamB'] if r['side']=='A' else draft['teamA']
                        targets=[r['career'],r['phase'].setdefault(phase,metrics()),seen.setdefault(pid,metrics())]
                        if match_venue:targets.append(r['venue'])
                        if opponent==expected:targets.append(r['opposition'])
                        for t in targets:
                            for k,v in delta.items():t[k]+=v
                    for pid in dismissed:
                        if pid not in ids:continue
                        r=player[pid];expected=draft['teamB'] if r['side']=='A' else draft['teamA']
                        targets=[r['career'],r['phase'].setdefault(phase,metrics()),seen.setdefault(pid,metrics())]
                        if match_venue:targets.append(r['venue'])
                        if len(opp)==1 and opp[0]==expected:targets.append(r['opposition'])
                        for t in targets:t['dismissals']+=1
                    if bat in ids and bowl in ids and ids[bat][2]!=ids[bowl][2]:
                        r=pairs.setdefault(bat+'|'+bowl,{'batter_id':bat,'bowler_id':bowl,'balls':0,'runs':0,'credited_dismissals':0,'matches':set()})
                        r['balls']+=bf;r['runs']+=runs;r['credited_dismissals']+=wicket;r['matches'].add(mid)
            if match_venue:venue_totals.append({'match_id':mid,'innings':j+1,'runs':runs_total})
        for pid,stat in seen.items():player[pid]['matches'].append({'date':matchdate,'match_id':mid,**stat})
    for r in player.values():
        history=sorted(r.pop('matches'),key=lambda m:(m['date'],m['match_id']),reverse=True)
        r['historical_matches']=len(history);r['recent_five']=history[:5];r['coverage']='OBSERVED' if history else 'NO_FORMAT_HISTORY'
    for r in pairs.values():r['matches']=len(r['matches'])
    return {'format':fmt,'gender':gender,'before':cutoff.isoformat(),'venue':draft.get('venue'),'players':list(player.values()),'matchups':list(pairs.values()),'venue_innings':venue_totals,'head_to_head':dict(head_to_head)}
