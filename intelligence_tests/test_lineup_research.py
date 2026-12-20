import pytest
import itertools
from gl_engine.intelligence.lineup_research import optimize

def example():
    players=[]; pool=[]
    roles=["WK","BAT","AR","BOWL"]
    for i in range(22):
        p={"id":str(i),"name":"Test player "+str(i),"side":"A" if i<11 else "B","mean":float(20+i),"quantiles":[float(10+i),float(20+i),float(40+i)]}
        players.append(p)
        pool.append({"id":p["id"],"side":p["side"],"role":roles[i%4],"credits":8.0,"ownership":float(i*4),"source":"test evidence"})
    rules={"credit_budget":100,"max_per_side":7,"role_limits":{r:[1,6] for r in roles},"captain_multiplier":2,"vice_multiplier":1.5,"source":"test rules"}
    return {"research_only":True,"players":players},pool,rules

@pytest.mark.parametrize("mode",["GL","SL"])
def test_valid_lineup(mode):
    r,p,rules=example()
    result=optimize(r,p,rules,mode,10 if mode=="GL" else 0)
    selected=result["players"]
    assert len(selected)==11 and len({x["id"] for x in selected})==11
    assert sum(x["captain"] for x in selected)==sum(x["vice_captain"] for x in selected)==1
    assert not any(x["captain"] and x["vice_captain"] for x in selected)
    assert result["credits"]<=100 and result["rank_probability"] is None
    assert all(sum(x["side"]==s for x in selected)<=7 for s in ("A","B"))
    assert all(1<=sum(x["role"]==k for x in selected)<=6 for k in rules["role_limits"])

def test_full_legal_cvc_space_is_exactly_proved():
    r, p, rules = example()
    result = optimize(r, p, rules, "GL", 10)
    proof = result["optimization_proof"]
    assert proof["legal_lineup_count"] == 612_672
    assert proof["c_v_assignments_per_lineup"] == 110
    assert proof["legal_c_v_assignment_count"] == 612_672 * 110
    assert proof["global_optimality_proven"] is True
    assert proof["materialized_c_v_assignment_table"] is False
    assert proof["solver_status"] == 0
    assert proof["solver_objective_error"] <= proof["optimality_tolerance"]
    assert proof["dual_bound"] is None or proof["dual_bound"] >= proof["enumerated_best_objective"] - 1e-7
    assert proof["solver_elapsed_seconds"] >= 0
    assert proof["enumeration_elapsed_seconds"] >= 0
    score = {p["id"]: .5 * p["mean"] + .5 * p["p90"] - p["ownership"] / 10
             for p in result["players"]}
    selected = [p["id"] for p in result["players"]]
    assignments = 0
    for captain, vice in itertools.permutations(selected, 2):
        value = (sum(score.values()) + score[captain] + .5 * score[vice])
        assert value <= proof["enumerated_best_objective"] + 1e-7
        assignments += 1
    assert assignments == 110
    captain = next(pid for pid in selected if next(p for p in result["players"] if p["id"] == pid)["captain"])
    vice = next(pid for pid in selected if next(p for p in result["players"] if p["id"] == pid)["vice_captain"])
    assert score[captain] == max(score.values())
    assert score[vice] == max(value for pid, value in score.items() if pid != captain)


def test_negative_scores_use_exact_top_two_cvc():
    r, p, rules = example()
    for i, player in enumerate(r["players"]):
        player["mean"] = -100.0 - i
        player["quantiles"] = [-120.0 - i, -100.0 - i, -80.0 - i]
    result = optimize(r, p, rules, "SL", 0)
    selected = result["players"]
    score = {p["id"]: .5 * p["mean"] + .5 * p["p10"] for p in selected}
    captain = next(p["id"] for p in selected if p["captain"])
    vice = next(p["id"] for p in selected if p["vice_captain"])
    assert result["optimization_proof"]["global_optimality_proven"] is True
    assert score[captain] == max(score.values())
    assert score[vice] == max(value for pid, value in score.items() if pid != captain)


def test_24_player_pool_expands_exact_cvc_audit():
    r, p, rules = example()
    for i, role, side in ((22, "WK", "A"), (23, "BOWL", "B")):
        r["players"].append({"id": str(i), "name": "Extra " + str(i), "side": side,
                             "mean": float(30 + i), "quantiles": [float(20 + i), float(30 + i), float(45 + i)]})
        p.append({"id": str(i), "side": side, "role": role, "credits": 8.0,
                  "ownership": 10.0, "source": "test evidence"})
    result = optimize(r, p, rules, "GL", 10)
    proof = result["optimization_proof"]
    assert len(result["players"]) == 11
    assert proof["legal_lineup_count"] == 2_105_459
    assert proof["legal_c_v_assignment_count"] == 2_105_459 * 110
    assert proof["global_optimality_proven"] is True
    assert proof["solver_objective_error"] <= proof["optimality_tolerance"]


def test_large_pool_does_not_claim_exhaustive_proof():
    r, p, rules = example()
    roles = ["WK", "BAT", "AR", "BOWL"]
    for i in range(22, 26):
        side = "A" if i < 24 else "B"
        r["players"].append({"id": str(i), "name": "Extra " + str(i), "side": side,
                             "mean": 30.0, "quantiles": [20.0, 30.0, 40.0]})
        p.append({"id": str(i), "side": side, "role": roles[i % 4], "credits": 8.0,
                  "ownership": 10.0, "source": "test evidence"})
    result = optimize(r, p, rules, "SL", 0)
    assert result["status"] == "OPTIMAL_RESEARCH_LINEUP_UNVERIFIED_SEARCH_SPACE"
    assert result["optimization_proof"]["global_optimality_proven"] is False
    assert result["optimization_proof"]["legal_lineup_count"] is None
    assert result["optimization_proof"]["assignment_coverage"] == "EXACT_MILP_SEARCH_SPACE_NOT_INDEPENDENTLY_ENUMERATED_DUE_SIZE"


def test_reject_missing_credit():
    r,p,rules=example()
    p[0]["credits"]=None
    with pytest.raises(ValueError): optimize(r,p,rules,"GL",10)


def test_reject_foreign_player():
    r,p,rules=example()
    p[0]["id"]="foreign"
    with pytest.raises(ValueError): optimize(r,p,rules,"SL",0)

def test_exact_integer_credit_constraint():
    r,p,rules=example()
    rules["exact_credits"]=88.0
    result=optimize(r,p,rules,"SL",0)
    assert result["credits"]==88.0
    p[0]["credits"]=8.001
    with pytest.raises(ValueError, match="two decimal"):
        optimize(r,p,rules,"SL",0)


def test_custom_credit_range_is_enforced():
    r,p,rules=example()
    rules["min_credits"]=89.0
    rules["max_credits"]=90.0
    with pytest.raises(ValueError, match="No proven optimal lineup"):
        optimize(r,p,rules,"SL",0)
    rules["min_credits"]=87.0
    result=optimize(r,p,rules,"SL",0)
    assert 87.0 <= result["credits"] <= 90.0


def test_impossible_budget():
    r,p,rules=example()
    rules["credit_budget"]=20
    with pytest.raises(ValueError): optimize(r,p,rules,"SL",0)


def test_portfolio_five_ranked_overlap_bounded():
    r, p, rules = example()
    res = optimize(r, p, rules, "GL", 10, num_teams=5, max_overlap=8)
    assert res["teams_generated"] == 5
    assert [l["rank"] for l in res["lineups"]] == [1, 2, 3, 4, 5]
    objs = [l["objective"] for l in res["lineups"]]
    assert all(a >= b - 1e-6 for a, b in zip(objs, objs[1:]))
    sets = [{x["id"] for x in l["players"]} for l in res["lineups"]]
    assert all(len(s) == 11 for s in sets)
    assert max(len(a & b) for i, a in enumerate(sets) for b in sets[i+1:]) <= 8
    assert res["lineups"][0]["optimization_proof"]["global_optimality_proven"] is True
    assert res["rank_one_claim"] is None
    # top-level fields mirror rank 1 for legacy single-lineup consumers
    assert {x["id"] for x in res["players"]} == sets[0]
