import numpy as np

from gl_engine.intelligence.warehouse_conditional import WarehouseConditionalModel


def test_warehouse_conditional_model_normalizes_and_uses_player_history():
    evidence = {"a": {"batting": {"deliveries": 100, "runs": 160, "dots": 20, "fours": 20, "sixes": 5, "dismissals": 5}}}

    model = WarehouseConditionalModel(evidence, np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    probabilities = model(batter_id="a", bowler_id="b", phase="POWERPLAY", legal_balls=0, runs=0, wickets=0, target=None, free_hit=False, venue="V", innings=1)
    assert np.isclose(probabilities.sum(), 1)
    assert probabilities[6] > 0
    other = WarehouseConditionalModel({}, np.array([.35, .4, .03, .01, .1, .02, .05, .03, .01]))
    assert np.array_equal(other(batter_id="missing", bowler_id="b", phase="POWERPLAY", legal_balls=0, runs=0, wickets=0, target=None, free_hit=False, venue="V", innings=1), other.global_probabilities)


def test_phase_bowler_and_free_hit_are_used_without_double_counting():
    from gl_engine.intelligence.warehouse import CricketEvidenceWarehouse
    from datetime import date

    def ball(r, extras=None, wickets=None):
        return dict(batter="aa", bowler="bb", extras=extras or {}, wickets=wickets or [],
                    runs=dict(batter=r, extras=sum((extras or {}).values()), total=r+sum((extras or {}).values())))

    doc = dict(info=dict(dates=["2025-01-01"], registry=dict(people={"aa":"a","bb":"b"}),
                         overs=20, balls_per_over=6),
               innings=[dict(overs=[dict(over=0, deliveries=[
                   ball(2), ball(3), ball(0, {"wides":1}), ball(0, {"noballs":1}),
                   ball(0, wickets=[dict(kind="bowled", player_out="aa")]),
                   ball(0, {"legbyes":1})])])])
    w = CricketEvidenceWarehouse()
    w.ingest("example", [("1",doc)])
    data = w.retrieve(cutoff=date(2025,2,1))["players"]
    counts = [0,0,1,1,0,0,1,1,1]
    assert data["a"]["batting"]["events"]["POWERPLAY"] == counts
    assert data["b"]["bowling"]["events"]["POWERPLAY"] == counts
    assert data["a"]["batting"]["excluded"] == 1
    m = WarehouseConditionalModel(data,np.ones(9),strength=9)
    p = m(batter_id="unseen",bowler_id="b",phase="POWERPLAY")
    assert np.allclose(p,(np.asarray(counts)+1)/14)
    assert np.allclose(m(batter_id="a",bowler_id="b",phase="DEATH"),1/9)
    assert m(batter_id="a",bowler_id="b",phase="POWERPLAY",free_hit=True)[6] == 0
    doc["meta"] = {"created": "2025-03-01"}
    assert not w.retrieve(cutoff=date(2025,2,1))["players"]


def test_paired_errors_cluster_both_innings_together():
    from gl_engine.intelligence.paired_holdout import summarize
    keys = ("runs", "wickets", "legal_balls")
    row = dict(actual=[dict.fromkeys(keys, 2), dict.fromkeys(keys, 3)],
               baseline=dict.fromkeys(keys, [[4,5]]),candidate=dict.fromkeys(keys, [[2,3]]))
    report = summarize([row,row])
    assert report["runs"]["paired_mae_delta_ci95"] == [-2.,-2.]
    assert report["wickets"]["candidate"]["coverage90"] == 1
