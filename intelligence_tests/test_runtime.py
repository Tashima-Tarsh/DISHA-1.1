import pytest
from gl_engine.intelligence.runtime import Call, Ref, catalog, execute

def test_catalog_matches_all_36_kernels():
    assert len(catalog()['models']) == 36

def test_dependency_execution():
    result = execute({'moments': Call('M01', ([2., 4.], Ref('weights'))),
                      'weights': Call('M02', ([0., 2.], 2.))})
    assert result['order'] == ['weights','moments']
    assert result['outputs']['moments']['mean'] == pytest.approx(8/3)
    assert result['status'] == 'EXECUTED_UNCALIBRATED'

def test_unknown_dependency_rejected():
    with pytest.raises(ValueError): execute({'a':Call('M01', (Ref('missing'), []))})

def test_cycle_rejected_before_execution():
    with pytest.raises(ValueError, match='cycle'):
        execute({'a':Call('M01', (Ref('b'), [])), 'b':Call('M02', (Ref('a'), 1))})

def test_failure_no_cross_run_outputs():
    execute({'a':Call('M02', ([0.],1.))})
    with pytest.raises(ValueError): execute({'b':Call('M01', (Ref('a'),[1]))})
