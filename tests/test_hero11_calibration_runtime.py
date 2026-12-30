import json
import numpy as np
from gl_engine.intelligence.generated_contest import (clone_scores, rank_scores, generate_fields,
    adjust_duplicate_share, GeneratedField, clone_model_version, field_duplication_artifact)
from gl_engine.intelligence.cvc_portfolio_guard import score_team_duplication_v3
from gl_engine.intelligence.hero11_predictions import artifact, estimate
from gl_engine.intelligence.contest_cohort_calibration import aggregate


def pool():
    return [dict(id=str(i),name="Glenn Maxwell" if i==0 else "Unknown "+str(i),eligible=True,
                 role=("WK","BAT","AR","BOWL")[i%4],credits=8,side="AB"[i%2],
                 ownership=1100/15,captain_ownership=100/15,vice_ownership=100/15)
            for i in range(15)]


def test_v3_and_rank_selected_model_are_used_only_after_cutoff():
    rows=pool()
    entries=[(0,0,tuple(range(11)),0,1,None),(0,0,tuple(range(11)),1,0,None)]
    old=dict(spots=150000,seed=1,hero11_match_date="2026-12-29")
    req=dict(old,hero11_match_date="2026-12-30")
    pairs=GeneratedField(np.array([list(range(11))]*4),np.array([0,0,0,1]),np.array([1,1,2,0]),15)
    scores=clone_scores(rows,entries,req,pairs)
    expected=score_team_duplication_v3(1/15,1/15,11/15,0,0,11,150000,modeled_pair_prob=.5)
    assert scores[0]==expected["clone_probability"]
    assert expected["joint_cvc_crowding"]["source"]=="MODELED_SELECTION_FIELD_PAIR"
    assert clone_model_version(old).endswith("v2")
    assert rank_scores(rows,entries,old) is None
    rank=rank_scores(rows,entries,req)
    assert set(rank)=={"top10","top100"} and len(rank["top10"])==2
    assert np.isfinite(rank["top10"]).all()


def test_historical_ownership_passes_later_holdout_and_preserves_supplied():
    h=artifact("hero11_history_v2")
    assert h["eligible"] and h["holdout_matches"]==3 and h["prior_training_contests"]==16
    assert all(x<=y for x,y in zip(h["validation"]["mae_pp"],h["validation"]["incumbent_mae_pp"]))
    rows=pool()
    rows[0]["ownership"]=52.
    for row in rows[1:]:
        row.update(ownership=None,captain_ownership=None,vice_ownership=None)
    latest=estimate(rows,day="2026-12-30")
    assert latest["0"]["ownership"]==52.
    assert rows[1]["ownership"] is None
    for k,total in zip(("ownership","captain_ownership","vice_ownership"),(1100,100,100)):
        assert abs(sum(p[k] for p in latest.values())-total)<1e-5


def test_field_target_groups_same_fixture_and_is_integrated():
    model=field_duplication_artifact()
    assert model["fixtures"]==19 and model["contests"]==20 and model["eligible"]
    assert model["heldout"]["mae"]<model["heldout"]["baseline_mae"]
    rows=pool()
    req=dict(spots=116511,seed=123,hero11_match_date="2026-12-30")
    rules=dict(credit_budget=100,max_per_side=7,role_limits={k:[1,6] for k in ["WK","BAT","AR","BOWL"]})
    a,b,_,_=generate_fields(rows,rules,req)
    for f in (a,b):
        fit=f.ownership_assumptions["empirical_duplicate_calibration"]
        assert fit["realized"]==f.duplicate_share
        assert abs(fit["realized"]-fit["target"])<=abs(fit["initial"]-fit["target"])+1/(req["spots"]-1)
        assert len(f.captain)==req["spots"]-1 and (f.captain!=f.vice).all()
        assert f.summary(rows)["rank_probability_calibrated"] is False
    assert not np.array_equal(a.codes,b.codes)


def test_prospective_gate_does_not_claim_missing_real_results():
    p=aggregate([])["prospective_rank_validation"]
    assert p["remaining_matches"]==20 and p["observed_top10_matches"]==0
    assert p["qualified"] is False
