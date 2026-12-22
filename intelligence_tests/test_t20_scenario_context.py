import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pytest

from gl_engine.intelligence import t20_scenario_context as sc
from gl_engine.intelligence.contest_cohort_calibration import aggregate


STATE={"innings":1,"legal_balls":0,"runs":0,"wickets":0,"recent_runs":0,
       "recent_wickets":0,"target":0,"free_hit":False,"toss_won_by_batting_side":True}


def artifact():
    k=sc.state_key(STATE)
    counts=[10,20,30,40,50,60,70,80,90,100]
    return {"schema":"t20_pre_delivery_context_v2","outcomes":list(sc.OUTCOMES),
            "gender":"male","revision":sc.REVISION,"promotion":False,
            "split_cutoffs":["2024-05-11","2025-09-11"],
            "global_counts":counts,"phase_counts":[[list(k[:2]),counts]],
            "state_counts":[[list(k),counts]],"league_state_counts":[[["bbl",*k],counts]],
            "venue_phase_counts":[[["bbl","MCG",*k[:2]],counts]],
            "prior_strengths":[100,500],"phase_prior_strength":50,"venue_prior_strength":500,"venue_weight":.3}


def test_exact_training_bands_and_normalization():
    model=sc.ContextModel(artifact(),"male")
    result=model.predict(STATE,league="BBL",venue="MCG",match_date="2026-12-21")
    assert sum(result["probabilities"].values())==pytest.approx(1)
    assert result["support_counts"]==dict.fromkeys(("phase","state","league_state","venue_phase"),550)
    # Separately reproduce the frozen v2 interpolation.
    c=artifact()["global_counts"]
    g=[(x+1)/560 for x in c]
    p=[(x+50*y)/600 for x,y in zip(c,g)]
    s=[(x+100*y)/650 for x,y in zip(c,p)]
    l=[(x+500*y)/1050 for x,y in zip(c,s)]
    v=[(x+500*y)/1050 for x,y in zip(c,p)]
    assert list(result["probabilities"].values())==pytest.approx([.7*x+.3*y for x,y in zip(l,v)])
    assert sc.state_key(dict(STATE,innings=2,target=170,legal_balls=90,runs=100,wickets=4,
                            recent_runs=14,recent_wickets=0))==(1,2,2,1,4,0,1,2,0,1)
    unknown=model.predict(STATE,league="ipl",venue="unknown",match_date="2026-12-21")
    assert not unknown["venue_exact_match"] and not unknown["league_state_observed"]
    assert sum(unknown["probabilities"].values())==pytest.approx(1)


@pytest.mark.parametrize("changes", [{"legal_balls":120},{"innings":2,"target":0},{"wickets":10},
    {"free_hit":1},{"recent_runs":1},{"innings":1,"target":1},{"runs":1}])
def test_invalid_states(changes):
    with pytest.raises(ValueError):sc.state_key(dict(STATE,**changes))


def test_cutoff_and_digest_validation(monkeypatch):
    model=sc.ContextModel(artifact(),"male")
    with pytest.raises(ValueError):
        model.predict(STATE,league="bbl",venue="MCG",match_date="2025-09-10")
    class Store:
        def get_object(self, **kwargs):
            return {"Body":io.BytesIO(b"{}")}
    with pytest.raises(RuntimeError,match="checksum"):
        sc.load(Store(),"male")


def observation(source="completed platform export", contest="c1"):
    return {"kind":"result","report":{
        "status":"COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED","platform":"Dream11","contest_id":contest,
        "match_id":"m1","result_source":source,"expected_entries":20,"observed_entries":20,
        "selection_and_score_reconciled":True,"rank":1,"sole_rank_one":True,"tied_rank_one":False,
        "team_recorded_at":"2026-12-20T00:00:00Z","contest_lock_at":"2026-12-20T01:00:00Z",
        "result_at":"2026-12-20T05:00:00Z","calibration":{"status":"SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION",
        "predicted_sole_probability":.2,"predicted_tied_probability":.1,
        "predicted_top_10_probability":.75,"predicted_top_1_percent_probability":.3}}}


def test_cohort_excludes_synthetic_and_reports_not_qualified():
    result=aggregate([observation(),observation("isolated synthetic engineering regression","c2")])
    assert result["qualifying_records"]==1
    assert result["excluded"]=={"unusable_source":1}
    assert result["qualified"] is False
    group=result["groups"]["SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"]
    assert group["sole_first"]["brier"]==pytest.approx(.64)
    assert group["tied_first"]["brier"]==pytest.approx(.01)
    assert aggregate([])["status"]=="NO_QUALIFYING_CONTEST_RECORDS"
    assert group["top_10"]["brier"]==pytest.approx(.0625)
    assert group["top_1_percent"]["brier"]==pytest.approx(.49)
    assert result["walk_forward"]["complete_forecast_records"]==0
    invalid=observation()
    invalid["report"]["calibration"]["predicted_top_1_percent_probability"]=.25
    with pytest.raises(ValueError,match="contradict field-size"):aggregate([invalid])
    assert aggregate([])["status"]=="NO_QUALIFYING_CONTEST_RECORDS"
    with pytest.raises(ValueError,match="distinct contest"):aggregate([observation(),observation()])


def test_handler_scenario_and_private_calibration(monkeypatch):
    monkeypatch.setenv("DATA_BUCKET","test-bucket")
    monkeypatch.setenv("ARCHIVE_SHA","a"*64)
    monkeypatch.setattr("boto3.client",lambda service: object())
    spec=importlib.util.spec_from_file_location("scenario_handler_test",
        Path(__file__).resolve().parents[1]/"infra/aws/research_runtime_handler.py")
    handler=importlib.util.module_from_spec(spec);spec.loader.exec_module(handler)
    monkeypatch.setattr(sc,"evaluate",lambda s3,**kwargs:{"status":"T20_CONTEXT_MODEL_INFERENCE","states":len(kwargs["states"])})
    event={"httpMethod":"POST","pathParameters":{"proxy":"t20/scenario"},
           "body":json.dumps({"gender":"male","match_date":"2026-12-21","league":"bbl","venue":"MCG",
                             "states":[STATE],"research_only":True})}
    assert handler.handler(event,None)["statusCode"]==200
    personal={"httpMethod":"POST","pathParameters":{"proxy":"contest/rank-calibration"},
              "body":json.dumps({"result_record_ids":[]})}
    assert handler.handler(personal,None)["statusCode"]==403
    monkeypatch.setattr(handler.research_records,"owner_from_event",lambda event:"private-owner")
    r=handler.handler(personal,None)
    assert r["statusCode"]==200
    assert json.loads(r["body"])["status"]=="NO_QUALIFYING_CONTEST_RECORDS"
