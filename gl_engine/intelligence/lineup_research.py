"""Evidence-bound fantasy research lineup solver (SciPy HiGHS MILP).
No default player attributes, rules, ownership or calibrated rank probabilities.
"""
import math
import itertools
import time
from decimal import Decimal, InvalidOperation
from functools import lru_cache
from scipy.optimize import milp, Bounds, LinearConstraint
import numpy as np

ROLES=("WK","BAT","AR","BOWL")


def credit_units(value, name="credit"):
    if isinstance(value, bool):
        raise ValueError("Invalid " + name)
    try:
        amount = Decimal(str(value))
        units = amount * 100
        if amount < 0 or amount > 500 or not amount.is_finite():
            raise ValueError("Invalid credit")
        if units != units.to_integral_value():
            raise ValueError("Credits must have at most two decimal places")
        return int(units)
    except InvalidOperation as exc:
        raise ValueError("Invalid " + name) from exc


def numeric(v, name, lo, hi):
    if type(v) not in (int,float) or not math.isfinite(v) or not lo<=v<=hi:
        raise ValueError("Invalid "+name)
    return float(v)

@lru_cache(maxsize=2)
def _all_rosters(n):
    return np.asarray(list(itertools.combinations(range(n), 11)), dtype=np.int8)


def _enumerate_legal_optimum(values, credits, sides, roles, *, min_credits, max_credits,
                             maximum, role_limits, captain_multiplier, vice_multiplier):
    """Independently audit all legal XIs and their exact best C/VC pairs.

    Each XI has 11*10 ordered distinct captain/vice-captain choices. With
    captain_multiplier > vice_multiplier > 1, the best assignment is always the
    top two scores in that XI, including when scores are negative.
    """
    count = 0
    best = -np.inf
    selection = None
    values = np.asarray(values, dtype=float)
    credits = np.asarray(credits, dtype=np.int64)
    all_rosters = _all_rosters(len(values))
    for start in range(0, len(all_rosters), 8192):
        idx = all_rosters[start:start + 8192]
        ok = (credits[idx].sum(axis=1) >= min_credits) & (credits[idx].sum(axis=1) <= max_credits)
        for side in ("A", "B"):
            ok &= (sides[idx] == side).sum(axis=1) <= maximum
        for role in ROLES:
            lo, hi = role_limits[role]
            role_count = (roles[idx] == role).sum(axis=1)
            ok &= (role_count >= lo) & (role_count <= hi)
        if ok.any():
            count += int(ok.sum())
            block = values[idx[ok]]
            top_two = np.partition(block, -2, axis=1)[:, -2:]
            objectives = block.sum(axis=1) + (captain_multiplier - 1) * top_two[:, 1] + (vice_multiplier - 1) * top_two[:, 0]
            batch_best = int(np.argmax(objectives))
            if float(objectives[batch_best]) > best:
                best = float(objectives[batch_best])
                selected_indices = idx[ok][batch_best]
                selected_scores = values[selected_indices]
                order = np.argsort(selected_scores, kind="stable")
                selection = {
                    "roster_indices": [int(i) for i in selected_indices],
                    "captain_index": int(selected_indices[order[-1]]),
                    "vice_captain_index": int(selected_indices[order[-2]]),
                }
    return {"legal_lineup_count": count, "best_objective": None if count == 0 else best,
            "best_selection": selection}


def optimize(report, pool, rules, mode, ownership_weight, num_teams=1, max_overlap=8):
    if mode not in ("GL","SL"): raise ValueError("Invalid mode")
    if type(num_teams) is not int or not 1<=num_teams<=5: raise ValueError("num_teams must be an integer in 1..5")
    if type(max_overlap) is not int or not 0<=max_overlap<=10: raise ValueError("max_overlap must be an integer in 0..10")
    if not isinstance(pool,list) or len(pool)<22 or not isinstance(rules,dict):
        raise ValueError("At least 22 confirmed players and explicit contest rules required")
    if set(rules) - {"credit_budget","max_per_side","role_limits","captain_multiplier","vice_multiplier","source","min_credits","max_credits","exact_credits"}:
        raise ValueError("Exact contest rules required")
    if not isinstance(rules["source"],str) or not rules["source"].strip() or len(rules["source"])>1000:
        raise ValueError("Contest rule source required")
    cap=numeric(rules["credit_budget"],"credit budget",1,500)
    min_credits = credit_units(rules.get("min_credits", 0), "minimum credits")
    max_credits = credit_units(rules.get("max_credits", rules["credit_budget"]), "maximum credits")
    if "exact_credits" in rules:
        exact = credit_units(rules["exact_credits"], "exact credits")
        min_credits = max_credits = exact
    if min_credits > max_credits:
        raise ValueError("Minimum credits exceed maximum credits")
    if max_credits > credit_units(cap):
        raise ValueError("Credit constraint exceeds total credit budget")

    maximum=numeric(rules["max_per_side"],"team maximum",6,11)
    if maximum!=int(maximum): raise ValueError("Integer team maximum required")
    cm=numeric(rules["captain_multiplier"],"captain multiplier",1,5)
    vm=numeric(rules["vice_multiplier"],"vice captain multiplier",1,cm)
    if cm<=vm: raise ValueError("Captain multiplier must exceed vice multiplier")
    penalty=numeric(ownership_weight,"ownership weight",0,100)
    if mode=="GL" and penalty<=0: raise ValueError("GL requires a positive explicit ownership weight")
    limits=rules["role_limits"]
    if not isinstance(limits,dict) or set(limits)!=set(ROLES): raise ValueError("Every role limit required")
    for role in ROLES:
        a=limits[role]
        if not isinstance(a,list) or len(a)!=2 or any(type(x)!=int for x in a) or not 0<=a[0]<=a[1]<=11: raise ValueError("Invalid role bounds")
    players=report.get("players")
    if not isinstance(players,list) or len(players)<22 or len(players)!=len(pool) or report.get("research_only") is not True:
        raise ValueError("Saved player analysis matching pool required")
    observed={p["id"]:p for p in players}
    if len(observed)!=len(players): raise ValueError("Analysis identities invalid")
    ids=set()
    means=[]; scores=[]; credits=[]; ownership=[]; rows=[]
    for p in pool:
        if not isinstance(p,dict) or set(p)!={"id","role","credits","ownership","side","source"}: raise ValueError("Exact player evidence fields required")
        pid=p["id"]
        if not isinstance(pid,str) or pid not in observed or pid in ids: raise ValueError("Pool must match saved analysis exactly")
        ids.add(pid); o=observed[pid]
        if p["side"]!=o["side"] or p["role"] not in ROLES or not isinstance(p["source"],str) or not p["source"].strip() or len(p["source"])>1000:
            raise ValueError("Player side, role and evidence source required")
        cr=credit_units(p["credits"])/100
        if not 0.1<=cr<=50:raise ValueError("Invalid credit")
        own=numeric(p["ownership"],"ownership percentage",0,100)
        mean=numeric(o["mean"],"model mean",-10000,10000)
        q=o["quantiles"]
        if not isinstance(q,list) or len(q)!=3: raise ValueError("Missing player quantiles")
        lo,med,hi=[numeric(x,"quantile",-10000,10000) for x in q]
        if not lo<=med<=hi: raise ValueError("Invalid quantiles")
        score=(mean+0.5*(hi-mean)-penalty*own/100) if mode=="GL" else (mean+0.5*(lo-mean))
        rows.append({**p,"name":o["name"],"mean":mean,"p10":lo,"p90":hi})
        credits.append(cr); ownership.append(own); means.append(mean); scores.append(score)
    n=len(rows)
    mat=[]; lower=[]; upper=[]
    def constraint(a,l,u): mat.append(a); lower.append(l); upper.append(u)
    def xrow(values): return list(values)+[0]*(2*n)
    constraint(xrow([1]*n),11,11)
    credit_values = [credit_units(value) for value in credits]
    constraint(xrow(credit_values),min_credits,max_credits)
    for side in ("A","B"): constraint(xrow([int(p["side"]==side) for p in rows]),0,maximum)
    for role in ROLES: constraint(xrow([int(p["role"]==role) for p in rows]),*limits[role])
    constraint([0]*n+[1]*n+[0]*n,1,1)
    constraint([0]*(2*n)+[1]*n,1,1)
    for i in range(n):
        a=[0]*(3*n);a[i]=-1;a[n+i]=1;a[2*n+i]=1;constraint(a,-np.inf,0)
    objective=np.array(scores+[s*(cm-1) for s in scores]+[s*(vm-1) for s in scores])
    lineups=[]
    for team_idx in range(num_teams):
        solve_started = time.perf_counter()
        result=milp(-objective,integrality=np.ones(3*n),bounds=Bounds(0,1),constraints=LinearConstraint(np.asarray(mat),lower,upper),options={"time_limit":8})
        solver_elapsed = time.perf_counter() - solve_started

        if result.status!=0 or result.x is None: raise ValueError("No proven optimal lineup under supplied rules")
        z=np.rint(result.x).astype(int)
        if np.max(np.abs(result.x-z))>1e-5 or np.any(np.asarray(mat)@z<np.asarray(lower)-1e-6) or np.any(np.asarray(mat)@z>np.asarray(upper)+1e-6): raise RuntimeError("Solver verification failed")
        mip_gap = getattr(result, "mip_gap", None)
        dual_bound = getattr(result, "mip_dual_bound", None)
        proof = {
            "legal_lineup_count": None,
            "c_v_assignments_per_lineup": 110,
            "legal_c_v_assignment_count": None,
            "assignment_coverage": "EXACT_MILP_SEARCH_SPACE_NOT_INDEPENDENTLY_ENUMERATED_DUE_SIZE" if team_idx==0 else "OVERLAP_CONSTRAINED_ROUND_NOT_INDEPENDENTLY_ENUMERATED",
            "materialized_c_v_assignment_table": False,
            "enumerated_best_objective": None,
            "solver_objective": float(objective @ z),
            "solver_objective_error": None,
            "optimality_tolerance": None,
            "global_optimality_proven": False,
            "solver_optimal_status": True,
            "solver_status": int(result.status),
            "solver_message": str(getattr(result, "message", "")),
            "solver_elapsed_seconds": solver_elapsed,
            "enumeration_elapsed_seconds": 0.0,
            "optimality_gap": float(mip_gap) if mip_gap is not None and np.isfinite(mip_gap) else None,
            "dual_bound": -float(dual_bound) if dual_bound is not None and np.isfinite(dual_bound) else None,
            "dual_bound_meaning": "UPPER_BOUND_ON_MAXIMIZED_PARTIAL_SCORE_OBJECTIVE",
        }
        if team_idx==0 and math.comb(n, 11) <= 5_000_000:
            audit_started = time.perf_counter()
            audit = _enumerate_legal_optimum(scores, credit_values,
                np.asarray([p["side"] for p in rows]), np.asarray([p["role"] for p in rows]),
                min_credits=min_credits, max_credits=max_credits, maximum=maximum,
                role_limits=limits, captain_multiplier=cm, vice_multiplier=vm)
            enumeration_elapsed = time.perf_counter() - audit_started
            if audit["legal_lineup_count"] == 0:
                raise ValueError("No proven optimal lineup under supplied rules")
            enumerated_objective = audit["best_objective"]
            objective_error = abs(float(objective @ z) - enumerated_objective)
            optimality_tolerance = 1e-9 * max(1.0, abs(enumerated_objective))
            if objective_error > optimality_tolerance:
                raise RuntimeError(f"Independent C/VC enumeration did not match MILP objective: {objective @ z} != {enumerated_objective}")
            proof.update({
                "legal_lineup_count": audit["legal_lineup_count"],
                "legal_c_v_assignment_count": audit["legal_lineup_count"] * 110,
                "assignment_coverage": "ALL_110_PER_LEGAL_LINEUP_EXACT_MILP_AND_VECTORIZED_ENUMERATION",
                "enumerated_best_objective": enumerated_objective,
                "solver_objective_error": objective_error,
                "optimality_tolerance": optimality_tolerance,
                "global_optimality_proven": True,
                "enumeration_elapsed_seconds": enumeration_elapsed,
            })
        selected=[dict(rows[i],captain=bool(z[n+i]),vice_captain=bool(z[2*n+i])) for i in range(n) if z[i]]
        weights=[(1+(cm-1)*z[n+i]+(vm-1)*z[2*n+i])*z[i] for i in range(n)]
        order=report.get("player_ids",[])
        covariance=np.asarray(report.get("covariance",[]),dtype=float)
        variance=None
        if len(order)==n and set(order)==ids and covariance.shape==(n,n) and np.isfinite(covariance).all():
            w=np.array([weights[[p["id"] for p in rows].index(pid)] for pid in order])
            variance=max(0,float(w@covariance@w))
        entry={"status": "OPTIMAL_RESEARCH_LINEUP" if proof["global_optimality_proven"] else "OPTIMAL_RESEARCH_LINEUP_UNVERIFIED_SEARCH_SPACE","rank":team_idx+1,"players":selected,"credits":round(sum(p["credits"] for p in selected),4),"modeled_partial_score_mean":float(np.dot(weights,means)),"modeled_partial_score_variance":variance,"objective":float(objective@z),"optimization_proof":proof,"rank_probability":None,"rank_one_claim":None,"guaranteed_unique":False,"rules":rules,"ownership_weight":penalty,"platform_evidence_status":"CALLER_SUPPLIED_UNVERIFIED","limitations":"Additive mean/quantile and ownership objective; covariance is a diagnostic, not a joint-tail optimization. Partial delivery scoring excludes fielding and is not calibrated fantasy or contest ranking. Caller-supplied roles, credits, ownership and rules are not independent platform evidence.","source":"SAVED_MATCH_RESEARCH_AND_CALLER_ATTESTED_CONTEST_EVIDENCE"}
        lineups.append(entry)
        if team_idx < num_teams-1:
            # Next team must differ sufficiently: overlap with this XI <= max_overlap.
            mat.append([int(z[i]) for i in range(n)]+[0]*(2*n)); lower.append(-np.inf); upper.append(max_overlap)
    if num_teams==1:
        lineups[0].pop("rank", None); lineups[0].pop("rank_one_claim", None)
        return lineups[0]
    portfolio=dict(lineups[0])
    portfolio.update({"lineups":lineups,"teams_generated":len(lineups),"rank_one_claim":None,"ranking_basis":"objective_desc_overlap_constrained","max_overlap":max_overlap})
    return portfolio
