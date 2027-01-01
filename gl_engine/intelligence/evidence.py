"""Historical identity and opportunity evidence from Cricsheet archives.

Name matches are conservative, scoped to the available registry, and never
establish current XI membership. Opportunity statistics are estimates, not
confirmed allocations. No live calls or synthetic records.
"""
import csv
import hashlib
import json
import re
import unicodedata
from collections import defaultdict
from datetime import date
from pathlib import Path
import numpy as np
from .delivery import _documents, _eligible, FORMAT_OVERS, artifact_format

VERSION='strike-historical-evidence-v1'


def normalized(name):
    return ' '.join(re.findall(r'\w+',unicodedata.normalize('NFKC',name).casefold()))


def alias_keys(name):
    clean=normalized(name)
    words=clean.split()
    keys={clean}
    if len(words)>1:
        keys.add(words[-1])
        keys.add(words[0][0]+' '+words[-1])
    return keys-{''}


def build_evidence(sources, *, gender, registry=None, before=None, match_format='T20'):
    """Deduplicate identical records across archives, reject conflicting IDs."""
    if gender not in ('male','female'):
        raise ValueError('Invalid gender')
    if match_format not in FORMAT_OVERS: raise ValueError('Invalid evidence format')
    aliases=defaultdict(set); players={}; seen={}; latest=None
    def player(pid):
        return players.setdefault(pid,{'positions':[0]*11,'bat_innings':0,
                                       'bowl_innings':0,'legal_balls':0,'all_bowl_innings':0,'all_legal_balls':0})
    for source in sources:
        for mid,raw in _documents(source):
            doc=json.loads(raw);info=doc.get('info',{})
            if not _eligible(info,gender,match_format):continue
            d=max(date.fromisoformat(v) for v in info['dates'])
            if before is not None and d>=before:continue
            digest=hashlib.sha256(raw).hexdigest()
            if mid in seen:
                if seen[mid]!=digest:raise ValueError('Conflicting match records: '+mid)
                continue
            seen[mid]=digest;latest=d if latest is None else max(latest,d)
            people=info['registry']['people']
            for name,pid in people.items():
                if not isinstance(pid,str) or not pid:raise ValueError('Invalid registry ID')
                for key in alias_keys(name):aliases[key].add(pid)
            squads=info.get('players',{})
            for innings in doc['innings']:
                if innings.get('super_over'):continue
                team=innings.get('team')
                order=[];legal=defaultdict(int)
                for over in innings['overs']:
                    for row in over['deliveries']:
                        for field in ('batter','non_striker'):
                            pid=people.get(row.get(field))
                            if pid and pid not in order:order.append(pid)
                        extras=row.get('extras',{})
                        if 'wides' not in extras and 'noballs' not in extras:
                            legal[people[row['bowler']]]+=1
                # Non-batting members are censored, never assigned an invented position.
                if len(order)<=11:
                    for pos,pid in enumerate(order):
                        p=player(pid);p['positions'][pos]+=1;p['bat_innings']+=1
                # Twelve listed participants are valid for impact-player matches.
                # Use full-length bowling innings, including zero overs for squad members.
                opposition=[people[n] for side,names in squads.items() if side!=team
                            for n in names if n in people]
                if team in squads and len(opposition) in (11,12) and len(set(opposition))==len(opposition) and 0<sum(legal.values())<=6*FORMAT_OVERS[match_format] and set(legal)<=set(opposition):
                    for pid in opposition:
                        p=player(pid);p['all_bowl_innings']+=1;p['all_legal_balls']+=legal.get(pid,0)
                        if sum(legal.values())==6*FORMAT_OVERS[match_format]:
                            p['bowl_innings']+=1;p['legal_balls']+=legal.get(pid,0)
    if not seen:raise ValueError('No eligible historical matches')
    if registry is not None:
        with Path(registry).open(encoding='utf-8-sig',newline='') as stream:
            for row in csv.DictReader(stream):
                pid=row.get('identifier','').strip()
                if not pid:continue
                for field in ('name','unique_name'):
                    for key in alias_keys(row.get(field) or ''):aliases[key].add(pid)
    return {'version':VERSION,'gender':gender,'match_format':match_format,'as_of':latest.isoformat(),'matches':len(seen),
            'archive_sha256':hashlib.sha256(json.dumps(seen,sort_keys=True).encode()).hexdigest(),
            'registry_sha256':hashlib.sha256(Path(registry).read_bytes()).hexdigest() if registry else None,
            'aliases':{k:sorted(v) for k,v in aliases.items()},'players':players}


class HistoricalEvidence:
    def __init__(self,data):
        if data.get('version')!=VERSION or data.get('gender') not in ('male','female'):
            raise ValueError('Invalid historical evidence artifact')
        self.match_format=artifact_format(data)
        if self.match_format not in FORMAT_OVERS: raise ValueError('Invalid evidence format')
        self.data=data
        self.as_of=date.fromisoformat(data['as_of'])
        if not isinstance(data.get('aliases'),dict) or not isinstance(data.get('players'),dict):
            raise ValueError('Invalid historical evidence index')

    def require_prior(self,fixture_date):
        if self.as_of>=fixture_date:
            raise ValueError('Historical evidence must precede fixture date')

    def resolve(self,name,pid=None,*,registry_ids=None):
        if pid is not None and registry_ids is not None and pid in registry_ids and pid not in self.data['players']:
            return {'id':pid,'name':name,'status':'RESOLVED_NO_HISTORICAL_OBSERVATIONS',
                    'identity_evidence':'CRICSHEET_REGISTER_IDENTIFIER_NOT_CURRENT_XI_VERIFICATION'}
        key=normalized(name)
        candidates=set(self.data['aliases'].get(key,[]))
        # Full names may have only abbreviated aliases in source scorecards.
        if not candidates and len(key.split())>1:
            words=key.split()
            candidates=set(self.data['aliases'].get(words[0][0]+' '+words[-1],[]))
        if pid is not None:
            if not isinstance(pid,str) or not pid.strip():
                raise ValueError('Invalid canonical player identity')
            if pid in self.data['players']:
                candidates={pid}
            elif pid not in candidates:
                raise ValueError('unresolved identity: '+name)
            else:
                candidates={pid}
        if len(candidates)>1:raise ValueError('ambiguous identity: '+name)
        if not candidates:raise ValueError('unresolved identity: '+name)
        return {'id':next(iter(candidates)),'name':name,
                'identity_evidence':'HISTORICAL_REGISTRY_MATCH_NOT_CURRENT_XI_VERIFICATION'}

    def opportunities(self,batters,bowlers,*,all_observed_innings=False):
        if len(batters)!=11 or len(set(batters))!=11 or len(set(bowlers))!=len(bowlers):
            raise ValueError('Invalid opportunity player set')
        # Laplace smoothing of observed batting-entry positions, not learned role certainty.
        positions=[]
        for pid in batters:
            p=self.data['players'].get(pid,{})
            counts=np.asarray(p.get('positions',[0]*11),float)
            if counts.shape!=(11,) or not np.isfinite(counts).all() or np.any(counts<0):
                raise ValueError('Invalid position evidence')
            positions.append(np.log((counts+0.5)/(counts.sum()+5.5)))
        weights=[]
        for pid in bowlers:
            p=self.data['players'].get(pid,{})
            if p and all_observed_innings and ('all_bowl_innings' not in p or 'all_legal_balls' not in p):
                raise ValueError('Rebuild evidence for all-innings workload')
            n=p.get('all_bowl_innings',0) if all_observed_innings else p.get('bowl_innings',0)
            balls=p.get('all_legal_balls',0) if all_observed_innings else p.get('legal_balls',0)
            if n<0 or balls<0 or balls>6*(FORMAT_OVERS[self.match_format]//5)*n:raise ValueError('Invalid workload evidence')
            weights.append(balls/n if n else 0.)
        return np.asarray(positions),np.asarray(weights)


def load_evidence(path, *, registry_path=None):
    evidence = HistoricalEvidence(json.loads(Path(path).read_text(encoding='utf-8')))
    if registry_path is not None:
        from .bbl_identity import IdentityRegistry
        evidence.registry = IdentityRegistry(Path(registry_path).read_bytes())
    return evidence
