import json
from datetime import date
import numpy as np
import pytest
from gl_engine.intelligence.evidence import build_evidence, HistoricalEvidence
from gl_engine.intelligence.models import m20, m21


def make_archive(tmp_path):
    source=tmp_path/'archive';source.mkdir()
    a=[f'A Player{i}' for i in range(11)]
    b=[f'B Player{i}' for i in range(11)]
    ids={n:f'{i:08x}' for i,n in enumerate(a+b)}
    for mid,d in [('one','2025-01-01'),('two','2025-02-01')]:
        overs=[]
        for i in range(20):
            overs.append({'over':i,'deliveries':[{'batter':a[0],'non_striker':a[1],
                'bowler':b[i%5], 'runs':{'batter':0,'extras':0,'total':0}} for _ in range(6)]})
        doc={'info':{'gender':'male','match_type':'T20','overs':20,'balls_per_over':6,
              'dates':[d],'players':{'A':a,'B':b},'registry':{'people':ids}},
             'innings':[{'team':'A','overs':overs}]}
        (source/f'{mid}.json').write_text(json.dumps(doc))
    return source,a,b,ids


def test_alias_resolution_and_bowling_weights(tmp_path):
    source,a,b,ids=make_archive(tmp_path)
    registry=tmp_path/'people.csv'
    registry.write_text('identifier,name,unique_name\n'+ids[a[0]]+',A Player0,Alex Player0\n')
    idx=HistoricalEvidence(build_evidence([source],gender='male',registry=registry))
    assert idx.resolve('Alex Player0')['id']==ids[a[0]]
    with pytest.raises(ValueError,match='ambiguous'):
        idx.resolve('Player0')
    assert idx.resolve('A Player0')['id']==ids[a[0]]
    order,weights=idx.opportunities([ids[n] for n in a], [ids[n] for n in b])
    assert order.shape==(11,11)
    assert order[0,0]>order[0,10]
    assert weights[:5].tolist()==[24.]*5
    assert weights[5:].tolist()==[0.]*6
    assert len(set(m20(order,np.random.default_rng(2))))==11
    attack=weights[:5]
    schedule=m21(attack,np.random.default_rng(3))
    assert len(schedule)==20 and max(np.bincount(schedule))==4


def test_listed_bowler_history_survives_an_additional_squad_member(tmp_path):
    source,a,b,ids=make_archive(tmp_path)
    path=source/'one.json'
    doc=json.loads(path.read_text())
    extra='B Substitute'
    doc['info']['players']['B'].append(extra)
    doc['info']['registry']['people'][extra]='substitute-id'
    path.write_text(json.dumps(doc))
    idx=build_evidence([source],gender='male',before=date(2025,2,1))
    bowler=idx['players'][ids[b[0]]]
    assert bowler['bowl_innings']==1
    assert bowler['legal_balls']==24
    assert idx['players'][ids[b[10]]]['bowl_innings']==1
    # A listed squad member has a censored opportunity, not invented workload.
    substitute=idx['players']['substitute-id']
    assert substitute['bowl_innings']==1
    assert substitute['legal_balls']==0


def test_unlisted_bowler_keeps_innings_excluded(tmp_path):
    source,a,b,ids=make_archive(tmp_path)
    path=source/'one.json'
    doc=json.loads(path.read_text())
    unlisted='Unlisted Bowler'
    doc['info']['registry']['people'][unlisted]='unlisted-id'
    doc['innings'][0]['overs'][0]['deliveries'][0]['bowler']=unlisted
    path.write_text(json.dumps(doc))
    idx=build_evidence([source],gender='male',before=date(2025,2,1))
    assert ids[b[1]] not in idx['players']
    assert ids[b[2]] not in idx['players']


def test_cutoff_and_duplicate_archives(tmp_path):
    source,a,b,ids=make_archive(tmp_path)
    idx=HistoricalEvidence(build_evidence([source,source],gender='male',before=date(2025,2,1)))
    assert idx.data['matches']==1
    assert idx.data['as_of']=='2025-01-01'
    with pytest.raises(ValueError,match='^Historical evidence must precede fixture date'):
        idx.require_prior(date(2025,1,1))


def test_canonical_registry_id_is_accepted_even_when_name_alias_is_missing(tmp_path):
    source,a,b,ids=make_archive(tmp_path)
    idx=HistoricalEvidence(build_evidence([source],gender='male'))
    assert idx.resolve(ids[a[0]],ids[a[0]])['id']==ids[a[0]]
    with pytest.raises(ValueError,match='unresolved'):
        idx.resolve('A Player0','ffffffff')


def test_unknown_identity_fails_closed(tmp_path):
    source,a,b,ids=make_archive(tmp_path)
    idx=HistoricalEvidence(build_evidence([source],gender='male'))
    with pytest.raises(ValueError,match='unresolved'):
        idx.resolve('Unknown person')
    with pytest.raises(ValueError,match='unresolved'):
        idx.resolve('A Player0','ffffffff')
