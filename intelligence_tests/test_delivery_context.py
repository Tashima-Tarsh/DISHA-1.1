from gl_engine.intelligence.delivery import _features,venue_key
def test_context_features_explicit():
    x=_features('a','b','POWERPLAY',False,venue=' Newlands, Cape Town ',innings=2,contextual=True)
    assert x['venue']=='newlands, cape town'
    assert x['venue_phase']=='newlands, cape town|POWERPLAY'
    assert x['matchup']=='a|b'
    assert x['innings']=='2'
    assert 'venue' not in _features('a','b','POWERPLAY',False)
