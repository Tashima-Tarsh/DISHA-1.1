from types import SimpleNamespace
import hashlib
import json
import numpy as np
import pytest
from gl_engine.intelligence.universal_matchday import batch_sizes, run_batches, write_bundle

def fixture(fmt="T20"):
    return SimpleNamespace(format=fmt,gender="male",team_a=[SimpleNamespace(role="BAT")]*11,
                           team_b=[SimpleNamespace(role="BOWL")]*11,
                           model_dump=lambda **kw: {"format":fmt})

def fake(f, *, n_sims, seed, **kw):
    assert kw["include_samples"] and kw["audit_ledgers"] and not kw["persist"]
    assert n_sims >= 2
    return {"player_ids":[str(i) for i in range(22)],
            "joint_samples":np.random.default_rng(seed).normal(size=(n_sims,22)).tolist(),
            "audited_innings":n_sims*2,"model":{"format":f.format},"historical_evidence":{},
            "rule_version":"test","coverage":"partial","opportunity_estimates":{},
            "team_totals":{"A":[120]*n_sims,"B":[121]*n_sims},
            "wickets":{"A":[5]*n_sims,"B":[4]*n_sims},
            "scenario_intelligence":{"sample_count":n_sims,"calibrated":False,
                "scenarios":[{"id":f"{i:02d}","count":n_sims if i==4 else 0,"match_count":n_sims if i==4 else 0,
                              "event_count":2*n_sims if i==4 else 0} for i in range(1,51)],
                "player_opportunities":{},"unavailable_scenarios":[]}}

@pytest.mark.parametrize("fmt",["T20","ODI"])
def test_batch_alignment_and_bundle(fmt,tmp_path):
    r,x=run_batches(fixture(fmt),directory=tmp_path,n_sims=9,seed=42,batch_size=4,analyze=fake)
    assert r["audited_innings"]==18 and r["win_counts"]=={"B":9}
    opening_failure = next(row for row in r["scenario_intelligence"]["scenarios"] if row["id"] == "04")
    assert opening_failure["match_count"] == 9
    assert opening_failure["event_count"] == 18
    assert opening_failure["frequency"] == 1
    assert x.shape==(9,22) and r["batch_sizes"]==[4,3,2]
    r2,x2=run_batches(fixture(fmt),directory=tmp_path,n_sims=9,seed=42,batch_size=4,analyze=fake)
    np.testing.assert_array_equal(x,x2)
    dest=tmp_path/"result"
    saved=write_bundle(dest,r,x)
    assert hashlib.sha256((dest/"joint_samples.npy").read_bytes()).hexdigest()==saved["sample_sha256"]
    assert json.loads((dest/"report.json").read_text())["n_sims"]==9

def test_odd_count_small_batches_and_resumable_checkpoints(tmp_path):
    calls = []
    checkpoint = tmp_path / "checkpoints"
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    (artifacts / "male.json").write_text("{}")
    (artifacts / "male-evidence.json").write_text("{}")

    def interrupted(f, **kwargs):
        calls.append(kwargs["seed"])
        if len(calls) == 2:
            raise RuntimeError("simulated worker interruption")
        return fake(f, **kwargs)

    with pytest.raises(RuntimeError, match="interruption"):
        run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                    analyze=interrupted, checkpoint_directory=checkpoint)
    assert (checkpoint.stat().st_mode & 0o077) == 0
    assert (checkpoint / "batch-0.json").exists()
    assert not (checkpoint / "batch-1.json").exists()
    assert len(calls) == 2
    result, samples = run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                                  analyze=fake, checkpoint_directory=checkpoint, resume=True)
    assert result["batch_sizes"] == [3, 2]
    assert result["checkpoint"]["completed_batches"] == 2
    assert len(calls) == 2
    assert samples.shape == (5, 22)
    fresh, fresh_samples = run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                                       analyze=fake)
    np.testing.assert_array_equal(fresh_samples, samples)
    odd, odd_samples = run_batches(fixture(), directory=artifacts, n_sims=3, seed=42, batch_size=2, analyze=fake)
    assert odd["batch_sizes"] == [3]
    assert odd_samples.shape == (3, 22)

    def must_not_run(*args, **kwargs):
        raise AssertionError("Completed checkpoints must be reused")

    repeated, repeated_samples = run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                                             analyze=must_not_run, checkpoint_directory=checkpoint, resume=True)
    np.testing.assert_array_equal(samples, repeated_samples)
    batch_path = checkpoint / "batch-0.json"
    corrupted = json.loads(batch_path.read_text())
    corrupted["result"]["joint_samples"] = []
    batch_path.write_text(json.dumps(corrupted))
    with pytest.raises(ValueError, match="checksum"):
        run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                    analyze=must_not_run, checkpoint_directory=checkpoint, resume=True)
    with pytest.raises(ValueError, match="differs"):
        run_batches(fixture(), directory=artifacts, n_sims=4, seed=42, batch_size=3,
                    analyze=fake, checkpoint_directory=checkpoint, resume=True)


def test_checkpoint_binds_model_bytes_and_recovers_stale_temp(tmp_path):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    model = artifacts / "male.json"
    evidence = artifacts / "male-evidence.json"
    model.write_text("{}")
    evidence.write_text("{}")
    checkpoint = tmp_path / "checkpoints"
    checkpoint.mkdir(mode=0o755)
    (checkpoint / "request.json.stale.tmp").write_text("partial")
    result, _ = run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                            analyze=fake, checkpoint_directory=checkpoint, resume=True)
    assert result["batch_sizes"] == [3, 2]
    assert (checkpoint.stat().st_mode & 0o077) == 0
    assert (checkpoint / "request.json").stat().st_mode & 0o077 == 0
    model.write_text('{"different": true}')
    with pytest.raises(ValueError, match="differs"):
        run_batches(fixture(), directory=artifacts, n_sims=5, seed=42, batch_size=3,
                    analyze=fake, checkpoint_directory=checkpoint, resume=True)


def test_batch_plan_never_creates_single_sample_tail():
    assert batch_sizes(129, 128) == [127, 2]
    assert batch_sizes(257, 128) == [128, 127, 2]
    assert batch_sizes(24, 8) == [8, 8, 8]
    assert batch_sizes(3, 2) == [3]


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


@pytest.mark.parametrize("fmt,competition",[("T20","IPL"),("T20","ILT20"),("ODI","ODI")])
def test_joint_batch_uses_complete_matrix_not_first_batch(fmt,competition,tmp_path):
    ids=[str(i) for i in range(22)]
    roles=("WK","BAT","AR","BOWL")
    pool=[dict(id=pid,name=pid,side="A" if i<11 else "B",role=roles[i%4],
               credits=8,ownership=25.,captain_ownership=5.,vice_ownership=3.,
               eligible=i in (*range(6),*range(11,16)),source="unit") for i,pid in enumerate(ids)]
    rules=dict(source="unit",credit_budget=100,exact_credit_targets=[88],
               max_per_side=7,role_limits={r:[1,5] for r in roles},
               captain_multiplier=2,vice_multiplier=1.5)
    def with_roster(*a,**kw):
        r=fake(*a,**kw)
        r["players"]=[{k:p[k] for k in ("id","name","side","role")} for p in pool]
        return r
    r,x=run_batches(fixture(fmt),directory=tmp_path,n_sims=30,seed=8,batch_size=10,
                    analyze=with_roster,competition=competition,contest={"pool":pool,"rules":rules})
    assert r["gl"]["audited_innings"]==60
    assert r["gl"]["scenario_blocks"]=={"proposal":10,"selection":10,"audit":10}
    assert r["gl"]["credits"]==88 and r["gl"]["competition"]==competition
    assert x.shape==(30,22)
    saved=write_bundle(tmp_path/"joint",r,x)
    assert saved["gl"]["rank_probability"] is None
    def drifting(*a,**kw):
        res=with_roster(*a,**kw)
        if kw["seed"]!=r["batch_seeds"][0]: res["players"][0]["role"]="BAT"
        return res
    with pytest.raises(RuntimeError,match="roster drift"):
        run_batches(fixture(fmt),directory=tmp_path,n_sims=30,seed=8,batch_size=10,
                    analyze=drifting,contest={"pool":pool,"rules":rules})
