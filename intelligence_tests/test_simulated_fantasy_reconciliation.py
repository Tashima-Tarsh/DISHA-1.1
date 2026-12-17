"""Scoring reconciliation for represented simulated dismissal events."""
import numpy as np
import pytest
from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from gl_engine.intelligence.event_model import DISMISSALS
from gl_engine.official_scoring import score_official

class Dismissals:
    def __init__(self, kind):
        self.kind = kind
    def conditional_probabilities(self, phase, venue=None):
        return {kind: float(kind == self.kind) for kind in DISMISSALS}

def wicket(**kwargs):
    return np.array([0., 0., 0., 0., 0., 0., 1., 0., 0.])

@pytest.mark.parametrize("kind", ["bowled", "lbw", "caught", "caught and bowled", "stumped", "run out"])
def test_full_match_dismissal_scorecard_reconciles(kind):
    a=[{"id":f"a{i}", "role":"WK" if i==0 else "BAT"} for i in range(11)]
    b=[{"id":f"b{i}", "role":"WK" if i==0 else "BAT"} for i in range(11)]
    def fielding(request):
        if request.dismissal=="stumped":
            return request.wicketkeeper
        if request.dismissal=="run out":
            return {request.fielding_xi[0]:"direct"}
        return request.fielding_xi[0]
    sim=BallByBallGenerativeSimulator(seed=42, delivery_model=wicket,
        dismissal_model=Dismissals(kind), fielding_model=fielding, wicketkeeper="a0")
    records=[]
    result=sim.simulate_match_samples(a,b,n_sims=1,bowling_attack_a=a[5:],bowling_attack_b=b[5:],
        wicketkeeper_b="b0",fielding_xi_a=[p["id"] for p in a],fielding_xi_b=[p["id"] for p in b],
        ledger_sink=records.append)
    card=result["player_stats"][0]
    assert all(t["ledger_verified"] for t in records[0]["innings"])
    assert sum(s["bowled_lbw"] for s in card.values())==(20 if kind in ("bowled","lbw") else 0)
    assert sum(s["catches"] for s in card.values())==(20 if kind in ("caught","caught and bowled") else 0)
    assert sum(s["stumpings"] for s in card.values())==(20 if kind=="stumped" else 0)
    assert sum(s["run_outs_direct"] for s in card.values())==(20 if kind=="run out" else 0)
    for i,pid in enumerate(result["player_ids"]):
        s=card[pid]
        expected=score_official(match_format="T20",role=s["role"],runs=s["runs"],
            fours=s["fours"],sixes=s["sixes"],balls_faced=s["balls"],wickets=s["wickets"],
            bowled_lbw=s["bowled_lbw"],overs_bowled=s["overs"],runs_conceded=s["conceded"],
            dots=s["dots"],maidens=s["maidens"],catches=s["catches"],stumpings=s["stumpings"],
            run_outs_direct=s["run_outs_direct"],run_outs_indirect=s["run_outs_indirect"],
            was_dismissed=s["out"],is_playing=True)["total_points"]
        assert result["samples"][0,i]==expected
