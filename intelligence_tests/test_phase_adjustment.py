from datetime import date
import hashlib
import json
import numpy as np
import pytest
from gl_engine.intelligence import phase_adjustment as pa
from gl_engine.intelligence.delivery import PHASES, OUTCOMES, WICKET

class FakeModel:
    match_format="T20"
    index={"batter=a","bowler=b"}
    artifact={"as_of":"2026-12-04"}
    def require_coverage(self,batters,bowlers):
        return None
    def __call__(self,**kwargs):
        return np.full(len(OUTCOMES),1/len(OUTCOMES))

def test_hash_bound_phase_adjustment(monkeypatch,tmp_path):
    model=tmp_path/"model.json"
    model.write_bytes(b"test model")
    ratio=[1.]*len(OUTCOMES)
    ratio[WICKET]=2.
    raw=json.dumps({"T20":{"status":"RETROSPECTIVE_DEVELOPMENT_DIAGNOSTIC_NOT_INDEPENDENT",
                 "model_sha256":hashlib.sha256(model.read_bytes()).hexdigest(),
                 "model_as_of":"2026-12-04","phase":{p:{"ratio":ratio,
                 "corrected_test_log_loss":1.5,"baseline_test_log_loss":1.6} for p in PHASES}}}).encode()
    artifact=tmp_path/"phase.json"
    artifact.write_bytes(raw)
    monkeypatch.setattr(pa,"DIAGNOSTIC_SHA256",hashlib.sha256(raw).hexdigest())
    kwargs=dict(artifact=artifact,model_path=model,gender="male",competition="ILT20",
                fixture_date=date(2026,12,17))
    adjusted=pa.PhaseAdjustedDelivery(FakeModel(),**kwargs)
    p=adjusted(batter_id="a",bowler_id="b",phase="POWERPLAY")
    assert p[WICKET]==pytest.approx(.2)
    assert p.sum()==pytest.approx(1.)
    assert adjusted.index == {"batter=a", "bowler=b"}
    assert adjusted.artifact["as_of"] == "2026-12-04"
    assert adjusted(batter_id="a",bowler_id="b",phase="POWERPLAY",free_hit=True)[WICKET]==0
    assert not adjusted.metadata()["promotion"]
    for changes in ({"gender":"female"},{"competition":"BBL"},{"fixture_date":date(2026,12,4)}):
        with pytest.raises(ValueError):
            pa.PhaseAdjustedDelivery(FakeModel(),**(kwargs|changes))
    model.write_bytes(b"changed")
    with pytest.raises(ValueError,match="model hash"):
        pa.PhaseAdjustedDelivery(FakeModel(),**kwargs)
