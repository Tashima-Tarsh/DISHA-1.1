import numpy as np
from scripts.build_hero11_full_rank_calibration import (CELLS,THRESHOLDS,counts,
    evaluate,fit,group,predict,cutoffs,C_BINS,V_BINS,S_BINS,DIFF_BINS,DIMS)
from gl_engine.intelligence.opponent_rank_calibration import historical_cdf,objective_score

def test_population_counts_every_ranked_entry_and_ordered_pair():
    ranks=np.arange(1,21)
    roster=np.tile(np.arange(11),(20,1))
    roster[17:,:2]=[1,0]
    totals,hits=counts(ranks,roster,20)
    assert totals.sum()==20
    assert hits.sum(0).tolist()==np.minimum(cutoffs(20),20).tolist()
    assert np.count_nonzero(totals)==2

def test_group_holds_out_same_fixture_price_contests():
    def make(contest):
        totals=np.zeros(CELLS);totals[0]=200
        hits=np.zeros((CELLS,len(THRESHOLDS)))
        hits[0]=np.minimum(cutoffs(200),200)
        return dict(contest=contest,spots=200,totals=totals,hits=hits)
    records=[make("X"),make("SA-W_vs_IND-W_2nd_Rs49"),make("SA-W_vs_IND-W_2nd_Rs5")]
    folds,metrics=evaluate(records)
    assert len(folds)==3
    assert group(records[1]["contest"])==group(records[2]["contest"])
    assert {f["fixture"] for f in folds}=={"X","SA-W_vs_IND-W_2nd"}
    assert metrics["top10"]["observed"]==30

def test_cdf_matches_training_transform_and_does_not_claim_unsupported_tier():
    lift=np.tile(np.linspace(.5,1.8,len(THRESHOLDS)),(CELLS,1))
    model=dict(schema="disha.hero11-full-opponent-rank.v1",bins=[C_BINS,V_BINS,S_BINS,DIFF_BINS],
               dims=DIMS,thresholds=THRESHOLDS,eligible=[False]+[True]*(len(THRESHOLDS)-1),lift=lift.tolist())
    out=historical_cdf(np.array([.04,.08]),np.array([.03,.05]),np.array([.51,.55]),np.array([2,3]),200000,model)
    expected=predict(lift,200000)
    from gl_engine.intelligence.opponent_rank_calibration import cell_index
    ix=cell_index(np.array([.04,.08]),np.array([.03,.05]),np.array([.51,.55]),np.array([2,3]),model)
    assert out["rank1"] is None
    assert np.allclose(out["top10"],expected[ix,list(THRESHOLDS).index("top10")])
    assert np.all(out["top10"]<=out["top100"])
    assert objective_score(out,"sole_first") is None

def test_production_artifact_covers_archived_contests_and_qualifies_only_supported_tiers():
    from gl_engine.intelligence.opponent_rank_calibration import artifact,summary,transport_cutoff
    m=artifact()
    assert m["contests"]==21 and m["fixtures"]==20
    assert m["clean_rows"]==sum(x["clean_rows"] for x in m["sources"])
    assert m["reported_members"]==sum(x["spots"] for x in m["sources"])
    assert m["clean_rows"]==m["reported_members"]==4957202
    assert all(x["complete_competition_rank_sequence"] for x in m["sources"])
    assert len(m["field_rank_replay"]["replays"])==m["contests"]
    assert sum(x["usable"] for x in m["field_rank_replay"]["replays"])>=15
    assert any(x.get("reconciliation")=="EXACT_LOCKED_TEAM_RANK_JOIN" and x["clean_rows"]==210941 for x in m["sources"])
    assert summary()["prospective_rank_probability_calibrated"] is False
    for i,k in enumerate(m["thresholds"]):
        if m["eligible"][i]:
            assert m["metrics"][k]["eligible"]
    for key,tier in [("top_5","top5"),("top_10","top10"),("top_100","top100"),("top_003_percent","top003pct")]:
        active=m["field_rank_transport"].get(tier,{}).get("eligible",False)
        result=transport_cutoff({"spots":210941,"hero11_match_date":"2026-12-30"},key)
        assert bool(result)==active
        if result:
            assert result["heldout_mae_log_rank"]<result["baseline_mae_log_rank"]
    assert transport_cutoff({"spots":210941,"hero11_match_date":"2026-12-29"},"top_10") is None
    assert transport_cutoff({"spots":210941,"hero11_match_date":"2026-12-30"},"sole_first") is None

def test_conditional_correction_keeps_raw_rank_metrics_and_exact_ties():
    from gl_engine.intelligence.generated_contest import evaluate
    field=np.tile(np.arange(1.,21.),(4,1))
    points=np.array([21.,16.,13.,5.])
    raw=evaluate(field,points)
    adjusted=evaluate(field,points,historical_cutoffs={"top_5":8})
    assert adjusted.pop("historical_rank_transport_counts")=={"top_5":3}
    assert raw==adjusted
    assert raw["top_5"]==2

def test_full_rank_path_used_by_generated_joint_optimizer():
    from intelligence_tests.test_generated_contest import fixture
    from gl_engine.intelligence.bbl_gl_joint import optimize_joint
    from gl_engine.intelligence.opponent_rank_calibration import rank_transports
    ids,rows,rules=fixture()
    # Synthetic fixture for code integration, never a real prediction.
    n=sum(r["eligible"] for r in rows)
    for r in rows:
        r.update(ownership=1100/n if r["eligible"] else 0.,
                 captain_ownership=100/n if r["eligible"] else 0.,
                 vice_ownership=100/n if r["eligible"] else 0.)
    rules.pop("max_captain_ownership")
    req={"spots":116511,"seed":7,"hero11_match_date":"2026-12-30"}
    draws=np.random.default_rng(5).normal(35,10,(24,22))
    result=optimize_joint(draws,ids,rows,rules,shortlist=10,credit_policy="EXPLICIT",
                          contest_simulation=req,objective="top_10")
    assert result["constraints_verified"]
    assert result["empirical_opponent_rank"]["prospective_rank_probability_calibrated"] is False
    assert set(result["modeled_rank_estimate"].get("historically_adjusted_rank_bands",{}))==set(rank_transports(req))
    assert result["rank_probability"] is None
    assert result["modeled_rank_estimate"]["rank_probability_calibrated"] is False
    assert all("empirical_opponent_rank" in pair for pair in result["cvc_shortlist"]["pairs"])

def test_rank_score_recovery_preserves_order_and_ties_without_inventing_points(monkeypatch):
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]/"scripts"))
    from replay_hero11_opponent_rank import relative_scores,score
    rng=np.random.default_rng(44)
    rosters=np.argsort(rng.random((18000,15)),axis=1)[:,:11]
    true=score(rosters,np.arange(15,dtype=float))
    distinct,counts=np.unique(-true,return_counts=True)
    rank=np.r_[1,1+np.cumsum(counts[:-1])][np.searchsorted(distinct,-true)]
    coeff,fit=relative_scores(rank,rosters,15,len(rank))
    recovered=np.round(score(rosters,coeff),7)
    ix=np.argsort(rank)
    assert fit["tie_nullspace_dimension"]>=2
    assert (np.diff(recovered[ix])[np.diff(rank[ix])==0]==0).all()
    assert (np.diff(recovered[ix])[np.diff(rank[ix])>0]<0).all()
