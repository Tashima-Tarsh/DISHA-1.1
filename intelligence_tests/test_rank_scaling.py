import numpy as np
from gl_engine.intelligence.models import m32


def test_rank_ties_and_reference_equivalence():
    rng=np.random.default_rng(42)
    x=rng.integers(-5,20,(4,40))
    expected=1+(x[:,None,:]>x[:,:,None]).sum(axis=2)
    np.testing.assert_array_equal(m32(x),expected)


def test_large_rank_vector_no_pairwise_allocation():
    scores=np.arange(180000,dtype=float)[None,:]
    rank=m32(scores)
    assert rank.shape==scores.shape
    assert rank[0,0]==180000 and rank[0,-1]==1
