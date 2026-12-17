from types import SimpleNamespace
import hashlib
import json
import numpy as np
import pytest
from gl_engine.intelligence.universal_matchday import run_batches, write_bundle

def fixture(fmt="T20"):
    return SimpleNamespace(format=fmt,team_a=[SimpleNamespace(role="BAT")]*11,
                           team_b=[SimpleNamespace(role="BOWL")]*11,
                           model_dump=lambda **kw: {"format":fmt})

def fake(f, *, n_sims, seed, **kw):
    assert kw["include_samples"] and kw["audit_ledgers"] and not kw["persist"]
    return {"player_ids":[str(i) for i in range(22)],
            "joint_samples":np.random.default_rng(seed).normal(size=(n_sims,22)).tolist(),
            "audited_innings":n_sims*2,"model":{"format":f.format},"historical_evidence":{},
            "rule_version":"test","coverage":"partial","opportunity_estimates":{},
            "team_totals":{"A":[120]*n_sims,"B":[121]*n_sims},
            "wickets":{"A":[5]*n_sims,"B":[4]*n_sims}}

@pytest.mark.parametrize("fmt",["T20","ODI"])
def test_batch_alignment_and_bundle(fmt,tmp_path):
    r,x=run_batches(fixture(fmt),directory=tmp_path,n_sims=9,seed=42,batch_size=4,analyze=fake)
    assert r["audited_innings"]==18 and r["win_counts"]=={"B":9}
    assert x.shape==(9,22) and r["batch_sizes"]==[4,3,2]
    r2,x2=run_batches(fixture(fmt),directory=tmp_path,n_sims=9,seed=42,batch_size=4,analyze=fake)
    np.testing.assert_array_equal(x,x2)
    dest=tmp_path/"result"
    saved=write_bundle(dest,r,x)
    assert hashlib.sha256((dest/"joint_samples.npy").read_bytes()).hexdigest()==saved["sample_sha256"]
    assert json.loads((dest/"report.json").read_text())["n_sims"]==9

def test_incomplete_ledger_rejected(tmp_path):
    def bad(*a,**kw):
        result=fake(*a,**kw)
        result["audited_innings"]=0
        return result
    with pytest.raises(RuntimeError,match="ledger"):
        run_batches(fixture(),directory=tmp_path,n_sims=4,seed=1,analyze=bad)

def test_no_silent_format_or_role_fallback(tmp_path):
    with pytest.raises(ValueError,match="Use T20"):
        run_batches(fixture("T10"),directory=tmp_path,n_sims=4,seed=1,analyze=fake)
    f=fixture()
    f.team_a[0].role=None
    with pytest.raises(ValueError,match="roles"):
        run_batches(f,directory=tmp_path,n_sims=4,seed=1,analyze=fake)
