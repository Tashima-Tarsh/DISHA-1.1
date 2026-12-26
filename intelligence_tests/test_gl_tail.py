import numpy as np
import pytest
from gl_engine.intelligence.gl_tail import feasible_rosters,threshold_scores
def test_strict_constraints():
    pool=[{'id':str(i),'side':'A' if i<11 else 'B','role':('WK','BAT','AR','BOWL')[i%4],'credits':9} for i in range(22)]
    r={'credit_budget':100,'max_per_side':7,'role_limits':{k:[1,5] for k in ('WK','BAT','AR','BOWL')},'captain_multiplier':2,'vice_multiplier':1.5,'source':'TEST_ONLY'}
    x=feasible_rosters(pool,r)
    assert x.shape[1]==11 and ((x<11).sum(1)<=7).all() and ((x>=11).sum(1)<=7).all()
    assert all((np.bincount(row%4,minlength=4)>=1).all() for row in x[:100])
    with pytest.raises(ValueError):feasible_rosters(pool,{**r,'credit_budget':98})
def test_field_threshold():
    samples=np.arange(22,dtype=float)[None,:]
    picks=np.tile(np.arange(11),(10000,1))
    result=threshold_scores(samples,(picks,np.full(10000,10),np.full(10000,9)),{'captain_multiplier':2,'vice_multiplier':1.5})
    assert result.tolist()==[69.5]

def test_ownership_field_fits_and_distinct_c_v():
    from gl_engine.intelligence.gl_tail import fit_field
    # Two supported rosters with one exchanged player; synthetic test only.
    rosters=np.array([list(range(11)),list(range(10))+[11]])
    pool=[{'ownership':100 if i<10 else 50 if i<12 else 0,'captain_pct':10 if i<10 else 0} for i in range(22)]
    fields,meta=fit_field(rosters,pool,field_size=10000)
    assert meta['feasible_rosters']==2
    assert meta['ownership_rmse']<.02
    for picks,c,v in fields.values():
        assert (c!=v).all() and ((picks==c[:,None]).sum(1)==1).all() and ((picks==v[:,None]).sum(1)==1).all()


def test_runner_uses_the_confirmed_batting_first_scenario(monkeypatch):
    from gl_engine.intelligence import gl_tail_runner
    rows = [f"{i} | Player {i} | {'A' if i < 11 else 'B'} | BAT | 9 | 10 | 5 | | | yes" for i in range(22)]
    draft = {'id': 'match', 'pool': '\n'.join(rows), 'attested': True, 'batFirst': 'B'}
    report = {'scenarios': {},
              'draft_sha256': 'digest', 'scoring': 'test', 'xi_evidence': 'confirmed',
              'venue_adjusted': False, 'model': {}}
    monkeypatch.setattr(gl_tail_runner, 'evaluate', lambda *args: report)
    monkeypatch.setattr(gl_tail_runner, 'solve_tail', lambda scenarios, pool, rules, **kwargs: {
        'scenario_keys': list(scenarios), 'pool_ids': [p['id'] for p in pool]})
    with pytest.raises(ValueError, match='scenario'):
        gl_tail_runner.run(draft, object(), object())
    report['scenarios'] = {'A': {'player_ids': [f'other-{i}' for i in range(22)]},
                           'B': {'player_ids': [str(i) for i in range(22)]}}
    result = gl_tail_runner.run(draft, object(), object())
    assert result['scenario_keys'] == ['A', 'B']
    assert result['pool_ids'] == [str(i) for i in range(22)]
    draft['batFirst'] = 'C'
    with pytest.raises(ValueError, match='scenario'):
        gl_tail_runner.run(draft, object(), object())

def test_hero11_reference_allows_rank1_2bat_formations():
    from gl_engine.intelligence.gl_tail_runner import HERO11_REFERENCE
    # 1 WK + 2 BAT + 5 AR + 3 BOWL on side A/B must be feasible under HERO11_REFERENCE
    roles = ['WK', 'BAT', 'BAT'] + ['AR'] * 5 + ['BOWL'] * 3
    pool = [{'id': str(i), 'side': 'A' if i < 11 else 'B', 'role': roles[i % 11], 'credits': 8.0} for i in range(22)]
    rosters = feasible_rosters(pool, HERO11_REFERENCE)
    assert len(rosters) > 0