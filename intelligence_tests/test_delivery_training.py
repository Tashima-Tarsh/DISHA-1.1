"""Unit tests use controlled inputs; runtime never synthesizes cricket data."""
import json
import numpy as np
import pytest
from gl_engine.intelligence.delivery import (OUTCOMES, classify, train, load_model, save_json)


def archive(tmp_path):
    for i, date in enumerate(['2024-01-01','2024-02-01','2024-03-01']):
        d=[]
        for outcome in OUTCOMES:
            row={'batter':'A','bowler':'B','runs':{'batter':0,'extras':0,'total':0}}
            if outcome in ('WIDE','NO_BALL'):
                row['extras']={'wides' if outcome=='WIDE' else 'noballs':1}
                row['runs'].update(extras=1,total=1)
            elif outcome=='WICKET':
                row['wickets']=[{'kind':'bowled','player_out':'A'}]
            else: row['runs'].update(batter=int(outcome),total=int(outcome))
            d.append(row)
        fixture={'info':{'match_type':'T20','gender':'male','overs':20,'balls_per_over':6,'dates':[date],
                          'registry':{'people':{'A':'aaaa0001','B':'bbbb0002'}}},
                 'innings':[{'overs':[{'over':o,'deliveries':d} for o in (0,6,15)]}]}
        (tmp_path/f'{i}.json').write_text(json.dumps(fixture))
    return tmp_path


def test_compound_outcomes_not_misrepresented():
    row={'batter':'A','bowler':'B','runs':{'batter':4,'extras':1,'total':5},'extras':{'noballs':1}}
    assert classify(row) is None
    row={'batter':'A','bowler':'B','runs':{'batter':0,'extras':0,'total':0},'wickets':[{'kind':'run out','player_out':'B'}]}
    assert classify(row) is None


def test_train_calibrate_persist_reload(tmp_path):
    artifact=train(archive(tmp_path),gender='male',train_end='2024-02-01',calibration_end='2024-03-01',min_rows=9)
    assert artifact['counts']['train']==27
    assert artifact['counts']['calibration']==27
    assert artifact['counts']['test']==27
    assert artifact['status']=='DELIVERY_MODEL_EVALUATED_NOT_CERTIFIED'
    assert artifact['metrics']['test']['log_loss'] >= 0
    path=tmp_path/'model.json'
    save_json(path,artifact)
    model=load_model(path)
    p=model(batter_id='aaaa0001',bowler_id='bbbb0002',phase='MIDDLE',free_hit=False)
    assert len(p)==9 and np.isclose(p.sum(),1) and np.all(p>=0)
    p2=model(batter_id='aaaa0001',bowler_id='bbbb0002',phase='MIDDLE',free_hit=True)
    assert p2[OUTCOMES.index('WICKET')]==0 and np.isclose(p2.sum(),1)
    with pytest.raises(ValueError,match='historical'): model.require_coverage(['absent'],['bbbb0002'])


def test_fail_closed_without_archive(tmp_path):
    with pytest.raises(ValueError,match='No eligible'): train(tmp_path,gender='male',train_end='2024-02-01',calibration_end='2024-03-01',min_rows=9)
    with pytest.raises(FileNotFoundError):load_model(tmp_path/'missing.json')


def test_artifact_schema_validated(tmp_path):
    path=tmp_path/'broken.json';path.write_text('{"version":1}')
    with pytest.raises(ValueError):load_model(path)


def test_it20_archive_and_automatic_chronology(tmp_path):
    archive(tmp_path)
    for p in tmp_path.glob('*.json'):
        doc=json.loads(p.read_text());doc['info']['match_type']='IT20';p.write_text(json.dumps(doc))
    result=train(tmp_path,gender='male',min_rows=9)
    assert result['train_end']=='2024-02-01' and result['calibration_end']=='2024-03-01'
    assert result['counts']=={'train':27,'calibration':27,'test':27}


def test_duplicate_match_ids_rejected(tmp_path):
    archive(tmp_path)
    sub=tmp_path/'duplicate';sub.mkdir();(sub/'0.json').write_bytes((tmp_path/'0.json').read_bytes())
    with pytest.raises(ValueError,match='Duplicate match ID'):
        train(tmp_path,gender='male',min_rows=9)



def test_multiple_match_dates_do_not_leak_across_splits(tmp_path):
    archive(tmp_path)
    p=tmp_path/'0.json'; doc=json.loads(p.read_text());doc['info']['dates']=['2024-01-01','2024-01-02'];p.write_text(json.dumps(doc))
    p=tmp_path/'1.json'; doc=json.loads(p.read_text());doc['info']['dates']=['2024-02-01','2024-02-02'];p.write_text(json.dumps(doc))
    doc['info']['dates']=['2024-01-31','2024-02-01'];(tmp_path/'cross-boundary.json').write_text(json.dumps(doc))
    result=train(tmp_path,gender='male',train_end='2024-02-01',calibration_end='2024-03-01',min_rows=9)
    assert result['counts']=={'train':27,'calibration':27,'test':27}
    assert result['excluded_boundary_matches']==1



@pytest.mark.parametrize('field', ['archive_sha256', 'train_end', 'scope', 'match_counts'])
def test_missing_artifact_metadata_fails_closed(tmp_path, field):
    artifact = train(archive(tmp_path), gender='male', min_rows=9)
    artifact.pop(field)
    path = tmp_path/'model.json'
    save_json(path, artifact)
    with pytest.raises(ValueError, match='Invalid delivery model artifact'):
        load_model(path)


def test_incomplete_metrics_fail_closed(tmp_path):
    artifact = train(archive(tmp_path), gender='male', min_rows=9)
    artifact['metrics']['test'].pop('log_loss')
    path = tmp_path/'model.json'
    save_json(path, artifact)
    with pytest.raises(ValueError, match='Invalid delivery model artifact'):
        load_model(path)


def test_regularization_is_explicit_and_preserves_chronology(tmp_path):
    artifact = train(archive(tmp_path), gender='male', regularization_c=0.01, min_rows=9)
    assert artifact['regularization_c'] == 0.01
    assert artifact['counts'] == {'train': 27, 'calibration': 27, 'test': 27}
    assert artifact['fit_scope'] == 'CHRONOLOGICAL_TRAIN_ONLY'


def test_default_regularization_is_compatible(tmp_path):
    default = train(archive(tmp_path), gender='male', min_rows=9)
    explicit = train(archive(tmp_path), gender='male', regularization_c=0.05, min_rows=9)
    assert default['coef'] == explicit['coef']
    assert default['intercept'] == explicit['intercept']
    assert default['metrics'] == explicit['metrics']


def test_invalid_regularization_fails_closed(tmp_path):
    for value in (0, -1, float('nan'), True):
        with pytest.raises(ValueError, match='regularization'):
            train(archive(tmp_path), gender='male', regularization_c=value, min_rows=9)


def test_individual_coverage_and_unseen_pair(tmp_path):
    source = archive(tmp_path)
    for p in source.glob('*.json'):
        doc = json.loads(p.read_text())
        doc['info']['registry']['people'].update({'C':'cccc0003','D':'dddd0004'})
        for over in doc['innings'][0]['overs']:
            rows = json.loads(json.dumps(over['deliveries']))
            for row in rows:
                row['batter'] = 'C'
                row['bowler'] = 'D'
                for wicket in row.get('wickets', []):
                    wicket['player_out'] = 'C'
            over['deliveries'].extend(rows)
        p.write_text(json.dumps(doc))
    artifact = train(source, gender='male', min_rows=9)
    path = tmp_path/'model.json'
    save_json(path, artifact)
    model = load_model(path)
    model.require_coverage(['aaaa0001', 'cccc0003'], ['bbbb0002', 'dddd0004'])
    p = model(batter_id='aaaa0001', bowler_id='dddd0004', phase='MIDDLE')
    assert np.isclose(p.sum(), 1) and np.all(p >= 0)
    with pytest.raises(ValueError, match='historical'):
        model.require_coverage(['absent'], ['dddd0004'])
