import numpy as np
import pytest
from gl_engine.intelligence.joint_statistics import joint_pair_report
from gl_engine.intelligence.actual_result import actual_result_report

def test_joint_pairs_derived_from_aligned_draws():
    ids=[str(i) for i in range(22)]
    x=np.tile(np.arange(4,dtype=float)[:,None],(1,22))
    x[:,1]=-x[:,0]
    x[:,2]=3
    r=joint_pair_report(ids,x,thresholds={p:0 for p in ids})
    assert r["pair_count"]==231
    assert len(r["pairs"])==231
    assert r["pairs"][0]["correlation"]==pytest.approx(-1)
    assert r["pairs"][1]["correlation"] is None
    assert r["pairs"][0]["both_exceed_count"]==1
    assert r["pairs"][0]["b_exceeds_given_a"]==.25
    assert r["covariance_method"]=="sample_covariance_no_fixed_shrinkage"
    assert not r["historical_pair_validation_complete"]
    with pytest.raises(ValueError):joint_pair_report(ids,x,thresholds={"0":0})

def test_retro_result_only_with_complete_actual_rows():
    args=dict(match_id="test",forecast_cutoff="2026-12-01T12:00:00+00:00",result_at="2026-12-01T20:00:00+00:00",result_source="test evidence",entry_id="a",expected_participants=3)
    entries=[{"entry_id":"a","actual_points":100},{"entry_id":"b","actual_points":110},{"entry_id":"c","actual_points":100}]
    out=actual_result_report(**args,entries=entries)
    assert out["rank"]==2 and out["tied_entries"]==2
    assert out["source_independently_verified"] is False
    assert actual_result_report(**args,entries=entries[:2])["rank"] is None
    with pytest.raises(ValueError):actual_result_report(**args,entries=entries[:2]+entries[:1])
