import copy
import json

import pytest
import numpy as np
from gl_engine.intelligence.bbl_matchday import decode_context,ContextModel,DynamicSpell,validate
from gl_engine.official_scoring import RULE_VERSION

def test_checksum():
    with pytest.raises(ValueError,match="checksum"):decode_context(b"invalid")
def test_surge_is_four_initial_and_forced_last_legal_start():
    c={"actual":[],"generic":[],"venue":[],"pair":[],"surge_risk":{}}
    m=ContextModel(None,c,"test",np.random.default_rng(4))
    assert m.phase(0,0)=="POWERPLAY" and m.phase(4,0)=="MIDDLE"
    assert m.phase(18,0)=="POWERPLAY" and m.start==18
    assert m.phase(19,0)=="POWERPLAY"
def test_cold_start_spell_is_legal():
    p=DynamicSpell({"spell_players":{}})
    ids=[str(i) for i in range(6)];used={};last=None;history={};rng=np.random.default_rng(1)
    for over in range(20):
        x=p.choose(ids,used,last,over,3,history,rng)
        assert x!=last and used.get(x,0)<4
        used[x]=used.get(x,0)+1;history[x]=over;last=x
    assert sum(used.values())==20 and max(used.values())<=4


def _replacement_request():
    ids=[f"{i:08x}" for i in range(24)]
    pool=[{"id":pid,"name":pid,"side":"A" if i<12 else "B","role":"BAT","source":"recorded BBL replay"} for i,pid in enumerate(ids)]
    teams={}
    for side,start in (("A",0),("B",12)):
        batting=ids[start:start+11]; fielder=ids[start+11]
        teams[side]={"batting_xi":batting,"designated_batter":batting[0],
            "designated_fielder":fielder,"keeper":batting[1],
            "bowling_candidates":batting[2:7]+[fielder]}
    return {"fixture":{"match_id":"observed-replacement","match_date":"2026-12-18",
        "venue":"recorded ground","source":"recorded BBL replay","teams":teams,
        "batting_first":"A","scoring_source":"recorded scoring profile",
        "scoring_rule_version":RULE_VERSION,"appearance_ids":[]},
        "pool":pool,"simulations":24,"seed":42,"research_only":True}


def test_designated_fielder_cannot_bowl():
    import copy
    request=_replacement_request()
    context={"as_of":"2026-12-17","fit_cutoff":"2026-12-17",
        "venue_matches":{"recorded ground":1},"spell_players":{}}
    with pytest.raises(ValueError,match="Designated fielder cannot be an active bowling candidate"):
        validate(request,context)
    legal=copy.deepcopy(request)
    for team in legal["fixture"]["teams"].values():
        team["bowling_candidates"]=team["batting_xi"][2:7]
    validate(legal,context)


def test_matchday_does_not_report_undefined_correlation_as_zero(monkeypatch):
    from gl_engine.intelligence import bbl_matchday as mod
    ids=[str(i) for i in range(22)]
    players={p:{"name":p,"side":"A" if i<11 else "B","role":"BAT"} for i,p in enumerate(ids)}
    fixture={"match_id":"test","match_date":"2026-12-18","source":"test only","teams":{
        s:{"designated_batter":None,"designated_fielder":None} for s in ("A","B")},
        "appearance_ids":[],"batting_first":"A","scoring_source":"test"}
    monkeypatch.setattr(mod,"validate",lambda request,context:(fixture,ids,players,None,None,"ground",[]))
    context={"as_of":"2026-12-17","match_ids":[],"venue_matches":{"ground":0},"role_scoring_matches":0,"power_surge_windows":[]}
    x=np.tile(np.arange(4,dtype=float)[:,None],(1,22))
    x[:,1]=-x[:,0]
    x[:,2]=3
    batch={"player_ids":ids,"audited_innings":8,"seed":42,"samples":x,
           "totals":np.zeros((4,2,2)),"early":np.zeros((4,2)),
           "opp_sum":np.zeros((22,5)),"surges":{},"wins":{}}
    report,_=mod.summarize({"cutoff":"2026-12-17"},context,{"simulations":4},[batch])
    matrix=report["correlation"]
    assert matrix[0][0]==pytest.approx(1)
    assert matrix[0][1]==pytest.approx(-1)
    assert matrix[0][2] is None
    assert matrix[2][0] is None
    assert matrix[2][2] is None
    import json
    json.dumps(report,allow_nan=False)


def test_listed_batting_order_preserves_input_and_historical_keeps_policy(monkeypatch):
    from gl_engine.intelligence import bbl_matchday as mod
    order=[f"{i:08x}" for i in range(11)]
    rng=np.random.default_rng(3)
    monkeypatch.setattr(mod,"m20",lambda logits,rng:list(reversed(range(11))))
    assert mod.resolve_batting_order(order,{},rng,"listed")==order
    assert mod.resolve_batting_order(order,{"batting_positions":{}},rng,"historical")==list(reversed(order))
    with pytest.raises(ValueError,match="Batting order mode"):
        mod.resolve_batting_order(order,{},rng,"invalid")


def test_batting_order_mode_validation():
    request=_replacement_request()
    context={"as_of":"2026-12-17","fit_cutoff":"2026-12-17",
        "venue_matches":{"recorded ground":1},"spell_players":{}}
    for team in request["fixture"]["teams"].values():
        team["bowling_candidates"]=team["batting_xi"][2:7]
    validate(request,context)
    request["batting_order_mode"]="listed"
    validate(request,context)
    request["batting_order_mode"]="invalid"
    with pytest.raises(ValueError,match="Batting order mode"):
        validate(request,context)


def _simple_ledger(wickets=()):
    rows = []
    runs = 0
    for index in range(120):
        runs += 1
        rows.append({"legal_before": index, "legal_after": index + 1,
                     "runs_before": runs - 1, "runs_after": runs,
                     "wickets_before": len([w for w in wickets if w < index]),
                     "wickets_after": len([w for w in wickets if w <= index]),
                     "batter": "p1", "bowler": "b1", "outcome": "1"})
    return rows


def test_batch_scenarios_are_derived_from_both_simulated_innings(monkeypatch):
    from gl_engine.intelligence import bbl_matchday as mod

    request = _replacement_request()
    for team in request["fixture"]["teams"].values():
        team["designated_batter"] = None
        team["designated_fielder"] = None
        team["bowling_candidates"] = team["batting_xi"][2:7]
    request["pool"] = request["pool"][:11] + request["pool"][12:23]
    context = {"as_of": "2026-12-17", "fit_cutoff": "2026-12-17",
               "venue_matches": {"recorded ground": 1}, "spell_players": {},
               "batting_positions": {}}
    fixture, ids, by, bats, fields, venue, cold = mod.validate(request, context)
    monkeypatch.setattr(mod, "validate", lambda request, context: (fixture, ids, by, bats, fields, venue, cold))
    class FakePrior:
        @staticmethod
        def fielding(rng):
            return None

    monkeypatch.setattr(mod, "restore", lambda data: FakePrior())
    class FakeContextModel:
        start = None

        def reset(self):
            self.start = None

    monkeypatch.setattr(mod, "ContextModel", lambda *args: FakeContextModel())

    class FakeSimulator:
        def __init__(self, **kwargs):
            self.calls = 0

        def simulate_innings(self, batting, bowling, target=None, trace=None, **kwargs):
            self.calls += 1
            trace.update(deliveries=_simple_ledger(), runs=120, wickets=2,
                         legal_balls=120, ledger_verified=True)
            return {}

        @staticmethod
        def compute_fantasy_points(stats, is_xi=True):
            return 0.0

    monkeypatch.setattr(mod, "BallByBallGenerativeSimulator", FakeSimulator)
    batch = mod.simulate_batch({"alpha": 1}, context, request, 24, 42)
    assert len(batch["scenario_intelligence"]["scenarios"]) == 50
    assert batch["scenario_intelligence"]["sample_count"] == 48
    report, _ = mod.summarize({"cutoff": "2026-12-17"}, {
        **context, "match_ids": [], "role_scoring_matches": 0, "power_surge_windows": [],
        "role_priors": {role: {"players": {}, "population": [0, 0]} for role in ("BAT", "BOWL", "AR", "WK")},
    }, request, [batch])
    assert report["scenario_intelligence"]["sample_count"] == 48
    assert len(report["scenario_intelligence"]["scenarios"]) == 50
    json.dumps(report["scenario_intelligence"], allow_nan=False)


def test_context_release_is_point_in_time_and_pinned(monkeypatch):
    import gzip
    import hashlib
    import io
    from gl_engine.intelligence import bbl_matchday as mod

    assert mod.context_release("2026-12-28")[0]=="2026-12-17"
    assert mod.context_release("2026-12-29")[0]=="2026-12-29"
    with pytest.raises(ValueError,match="No point-in-time"):
        mod.context_release("2026-12-16")
    # Synthetic bytes test verification behavior; never substitute for S3 data.
    raw=gzip.compress(json.dumps({"schema_version":"disha.bbl.matchday-context.v1",
        "fit_cutoff":"2026-12-29","as_of":"2026-12-21","match_ids":["test"]}).encode())
    release=("2026-12-29","test-only",hashlib.sha256(raw).hexdigest(),"2026-12-21",1)
    monkeypatch.setattr(mod,"CONTEXT_RELEASES",(release,))
    class FakeS3:
        def get_object(self,**kwargs):
            assert kwargs["Key"]=="test-only"
            return {"Body":io.BytesIO(raw)}
    context=mod.load_context(FakeS3(),"2026-12-29")
    assert context["verified_sha256"]==release[2]
    assert context["verified_key"]==release[1]
    with pytest.raises(ValueError,match="checksum"):
        mod.decode_context(raw+b"tamper")
