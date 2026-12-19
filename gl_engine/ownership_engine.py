"""Observed marginals and conditional optimal-XI frequencies, without imputation.

Only an explicit legality-constrained optimum for each complete joint score row
contributes to the frequencies. Equal optima are represented by one deterministic
solver choice; this is not a field-ownership or rank probability model.
"""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Optional
import math
from decimal import Decimal
import numpy as np

def _pct(value):
    if value is None:
        return None
    if isinstance(value,bool) or not isinstance(value,(int,float)) or not math.isfinite(value) or not 0<=value<=100:
        raise ValueError("Ownership percentage must be in 0-100")
    return float(value)


def _units(value):
    if isinstance(value,bool):
        raise ValueError("Numeric credit/score required")
    d=Decimal(str(value))*100
    if not d.is_finite() or d!=d.to_integral_value() or abs(d)>10**9:
        raise ValueError("Finite credit/score precision must be at most two decimals")
    return int(d)


def optimal_frequencies(samples, pool, rules):
    """Solve every supplied joint row under explicit platform rules, without a proxy."""
    from ortools.sat.python import cp_model
    if not isinstance(rules,dict) or not {"source","credit_budget","role_limits","max_per_side","captain_multiplier","vice_multiplier"}<=set(rules):
        raise ValueError("Explicit sourced contest rules required")
    if not isinstance(rules["source"],str) or not rules["source"].strip() or rules["captain_multiplier"]!=2 or rules["vice_multiplier"]!=1.5:
        raise ValueError("Sourced 2x/1.5x contest scoring required")
    ids=[p["id"] for p in pool]; n=len(ids)
    x=np.asarray(samples,dtype=float)
    if not 11<=n<=24 or len(set(ids))!=n or x.ndim!=2 or x.shape[1]!=n or not len(x) or not np.isfinite(x).all():
        raise ValueError("Complete aligned finite joint-score scenarios required")
    sides={p["side"] for p in pool}
    roles=("WK","BAT","AR","BOWL")
    rl=rules["role_limits"]; cap=rules["max_per_side"]
    if len(sides)!=2 or set(rl)!=set(roles) or type(cap)!=int or not 6<=cap<=11 or any(p["role"] not in roles for p in pool):
        raise ValueError("Explicit two-side and role rules required")
    if any(not isinstance(v,(list,tuple)) or len(v)!=2 or any(type(k)!=int for k in v) or not 0<=v[0]<=v[1]<=11 for v in rl.values()):
        raise ValueError("Invalid role bounds")
    cr=[_units(p["credits"]) for p in pool]
    if any(v<=0 for v in cr):
        raise ValueError("Positive sourced credits required")
    budget=_units(rules["credit_budget"])
    lower=_units(rules.get("min_credits",0)); upper=_units(rules.get("max_credits",rules["credit_budget"]))
    if not 0<=lower<=upper<=budget:
        raise ValueError("Invalid credit bounds")
    targets=rules.get("exact_credit_targets")
    if targets is not None:
        if "min_credits" in rules or "max_credits" in rules or not isinstance(targets,list) or not targets:
            raise ValueError("Use exact targets or a credit interval")
        targets=sorted({_units(t) for t in targets})
        if any(t<=0 or t>budget for t in targets):
            raise ValueError("Exact credits outside budget")
    model=cp_model.CpModel()
    a=[model.NewBoolVar(f"x_{i}") for i in range(n)]
    c=[model.NewBoolVar(f"c_{i}") for i in range(n)]
    v=[model.NewBoolVar(f"v_{i}") for i in range(n)]
    model.Add(sum(a)==11);model.Add(sum(c)==1);model.Add(sum(v)==1)
    for i,p in enumerate(pool):
        model.Add(c[i]+v[i]<=a[i])
        if p.get("eligible") is not True:
            model.Add(a[i]==0)
    cost=sum(cr[i]*a[i] for i in range(n))
    model.Add(cost>=lower);model.Add(cost<=upper)
    if targets is not None:
        credit=model.NewIntVarFromDomain(cp_model.Domain.FromValues(targets),"credit_target")
        model.Add(cost==credit)
    for side in sorted(sides):
        k=sum(a[i] for i,p in enumerate(pool) if p["side"]==side)
        model.Add(k<=cap)
        model.Add(k>=1)
    for role in roles:
        k=sum(a[i] for i,p in enumerate(pool) if p["role"]==role)
        model.Add(k>=rl[role][0]);model.Add(k<=rl[role][1])
    counts=np.zeros((3,n),dtype=np.int64)
    solver=cp_model.CpSolver()
    solver.parameters.num_search_workers=1
    solver.parameters.max_time_in_seconds=5
    for row in x:
        units=[_units(float(p)) for p in row]
        model.Maximize(sum(units[i]*(2*a[i]+2*c[i]+v[i]) for i in range(n)))
        if solver.Solve(model)!=cp_model.OPTIMAL:
            raise ValueError("Exact scenario optimum not established; frequencies unavailable")
        for j,variables in enumerate((a,c,v)):
            counts[j]+=np.array([solver.Value(z) for z in variables])
    return {pid:{"optimal_xi_inclusion_prob":float(counts[0,i]/len(x)),
                 "optimal_captain_prob":float(counts[1,i]/len(x)),
                 "optimal_vice_captain_prob":float(counts[2,i]/len(x))} for i,pid in enumerate(ids)}


@dataclass
class OwnershipIntelligence:
    player_id:str
    projected_ownership:Optional[float]
    captain_ownership:Optional[float]
    vice_captain_ownership:Optional[float]
    optimal_xi_inclusion_prob:Optional[float]
    optimal_captain_prob:Optional[float]
    optimal_vice_captain_prob:Optional[float]
    player_leverage:Optional[float]
    captain_leverage:Optional[float]
    vice_captain_leverage:Optional[float]
    ownership_available:bool


@dataclass
class OwnershipField:
    match_id:str
    total_entries:Optional[int]
    players:dict
    data_provenance:dict

    def get_player(self,player_id):return self.players.get(player_id)
    def get_top_owned(self,n=10):
        return sorted((p for p in self.players.values() if p.projected_ownership is not None),key=lambda p:-p.projected_ownership)[:n]
    def get_top_leverage(self,n=10):
        return sorted((p for p in self.players.values() if p.player_leverage is not None),key=lambda p:-p.player_leverage)[:n]


class OwnershipEngine:
    def __init__(self,seed=None):self.seed=seed

    def build_ownership_field(self,match_intelligence, simulation_results=None,total_entries=None,*,pool=None,rules=None):
        if total_entries is not None and (type(total_entries)!=int or total_entries<1):
            raise ValueError("Positive contest entry count required")
        participants=match_intelligence.players
        frequencies={}
        if simulation_results is not None and pool is not None and rules is not None:
            ids=[p["id"] for p in pool]
            if set(ids)!=set(participants) or any(p["role"]!=participants[p["id"]].role or p["side"]!=participants[p["id"]].team for p in pool):
                raise ValueError("Pool identity, role and side must match the supplied evidence")
            rows=[[sim.player_stats[pid]["fantasy_points"] for pid in ids] for sim in simulation_results]
            frequencies=optimal_frequencies(rows,pool,rules)
        observed={}
        def leverage(prob,pct):
            return prob/(pct/100) if prob is not None and pct is not None and pct>0 else None
        for pid,intel in participants.items():
            own=_pct(intel.projected_ownership) if intel.ownership_available else None
            cap=_pct(intel.captain_ownership); vice=_pct(intel.vice_captain_ownership)
            probs=frequencies.get(pid,{})
            a=probs.get("optimal_xi_inclusion_prob");c=probs.get("optimal_captain_prob");v=probs.get("optimal_vice_captain_prob")
            observed[pid]=OwnershipIntelligence(pid,own,cap,vice,a,c,v,leverage(a,own),leverage(c,cap),leverage(v,vice),own is not None)
        return OwnershipField(match_intelligence.match_id,total_entries,observed,{"status":"CONDITIONAL_OPTIMAL_SCENARIO_FREQUENCIES" if frequencies else "FREQUENCIES_UNAVAILABLE","rank_calibrated":False,"tie_policy":"ONE_OPTIMAL_SOLVER_CHOICE"})


def get_ownership_engine(seed=None):return OwnershipEngine(seed)
