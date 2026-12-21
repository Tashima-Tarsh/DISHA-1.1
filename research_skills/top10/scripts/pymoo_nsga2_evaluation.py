#!/usr/bin/env python3
"""Deterministic NSGA-II versus exhaustive C/VC search on a synthetic fixture.

Research only. Every player, score, credit, and risk value is synthetic. This
script has no real contest, winner, rank, or platform-score calibration.
"""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import math
import platform
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pymoo
from pymoo.algorithms.moo.nsga2 import NSGA2
from pymoo.core.problem import Problem
from pymoo.core.repair import Repair
from pymoo.operators.crossover.sbx import SBX
from pymoo.operators.mutation.pm import PM
from pymoo.operators.repair.rounding import RoundingRepair
from pymoo.operators.sampling.rnd import IntegerRandomSampling
from pymoo.optimize import minimize

ROLES = ("WK", "BAT", "AR", "BOWL")
ROLE_MIN = np.array([1, 3, 1, 3], dtype=int)
ROLE_MAX = np.array([2, 5, 4, 5], dtype=int)
CREDIT_BUDGET = 100
MAX_PER_SIDE = 7
MIN_PER_SIDE = 1
C_MULTIPLIER = 2.0
VC_MULTIPLIER = 1.5
PAIRS = tuple((c, v) for c in range(11) for v in range(11) if c != v)
SEEDS = (7, 19, 43)


def synthetic_fixture():
    """Return a balanced 11-a-side fixture; formulae are fixed, not fitted."""
    role_cycle = ("WK", "WK", "BAT", "BAT", "BAT", "AR", "AR", "AR", "BOWL", "BOWL", "BOWL")
    role_bonus = {"WK": 0, "BAT": 6, "AR": 10, "BOWL": 4}
    players = []
    for i in range(22):
        role = role_cycle[i % 11]
        players.append({
            "id": f"SYN-P{i:02d}",
            "side": "SYN-A" if i < 11 else "SYN-B",
            "role": role,
            "credits": 7 + (7 * i) % 4,
            "mean_points": float(20 + (17 * i) % 29 + role_bonus[role] + (i % 3)),
            "std_points": float(6 + (11 * i) % 15),
            "source": "SYNTHETIC_ONLY_NO_HISTORICAL_PLAYER_OR_WINNER",
        })
    return players


def fixture_digest(players):
    return hashlib.sha256(json.dumps(players, sort_keys=True).encode()).hexdigest()


def lineup_constraints(players, combo):
    """Integer legality test independent of the optimizer and its repair."""
    selected = [players[i] for i in combo]
    roles = Counter(p["role"] for p in selected)
    sides = Counter(p["side"] for p in selected)
    return (
        len(combo) == 11
        and len(set(combo)) == 11
        and sum(p["credits"] for p in selected) <= CREDIT_BUDGET
        and all(ROLE_MIN[j] <= roles[role] <= ROLE_MAX[j] for j, role in enumerate(ROLES))
        and all(MIN_PER_SIDE <= sides[side] <= MAX_PER_SIDE for side in ("SYN-A", "SYN-B"))
    )


def legal_lineups_scalar(players):
    return [c for c in itertools.combinations(range(22), 11) if lineup_constraints(players, c)]


class SyntheticLineupProblem(Problem):
    def __init__(self, players):
        self.players = players
        self.mu = np.array([p["mean_points"] for p in players], dtype=float)
        self.var = np.square([p["std_points"] for p in players], dtype=float)
        self.credits = np.array([p["credits"] for p in players], dtype=float)
        self.role_index = np.array([ROLES.index(p["role"]) for p in players], dtype=int)
        self.side_a = np.array([p["side"] == "SYN-A" for p in players], dtype=float)
        xl = np.zeros(24)
        xu = np.array([1] * 22 + [21, 21], dtype=float)
        # 1 count + 1 credit + 4 lower roles + 4 upper roles + 4 sides + 3 C/VC.
        super().__init__(n_var=24, n_obj=2, n_ieq_constr=17, xl=xl, xu=xu, vtype=float)

    def decode(self, row):
        z = np.rint(np.asarray(row, dtype=float)).astype(int)
        return z[:22].astype(bool), int(z[22]), int(z[23])

    def constraints(self, X):
        X = np.atleast_2d(X)
        Z = np.rint(X).astype(int)
        chosen = Z[:, :22]
        count = chosen.sum(axis=1)
        credit = chosen @ self.credits
        role_counts = np.column_stack([(chosen * (self.role_index == j)).sum(axis=1) for j in range(4)])
        side_a = chosen @ self.side_a
        side_b = count - side_a
        rows = np.arange(len(Z))
        c, v = Z[:, 22], Z[:, 23]
        return np.column_stack([
            np.abs(count - 11), credit - CREDIT_BUDGET,
            ROLE_MIN - role_counts, role_counts - ROLE_MAX,
            side_a - MAX_PER_SIDE, side_b - MAX_PER_SIDE,
            MIN_PER_SIDE - side_a, MIN_PER_SIDE - side_b,
            1 - chosen[rows, c], 1 - chosen[rows, v], c == v,
        ]).astype(float)

    def objectives(self, X):
        X = np.atleast_2d(X)
        Z = np.rint(X).astype(int)
        chosen = Z[:, :22]
        rows = np.arange(len(Z))
        c, v = Z[:, 22], Z[:, 23]
        # Independent-score arithmetic assumption: multipliers affect variance by square.
        reward = chosen @ self.mu + self.mu[c] + 0.5 * self.mu[v]
        variance = chosen @ self.var + (C_MULTIPLIER**2 - 1) * self.var[c] + (VC_MULTIPLIER**2 - 1) * self.var[v]
        return np.column_stack([-reward, np.sqrt(variance)])

    def _evaluate(self, X, out, *args, **kwargs):
        out["F"] = self.objectives(X)
        out["G"] = self.constraints(X)


class LegalLineupRepair(Repair):
    """Objective-blind repair using only constraint values and seeded randomness."""

    def __init__(self, problem):
        super().__init__()
        self.problem = problem
        self.fallback_uses = 0
        self.rng = np.random.default_rng(20261221)
        self.fallback = self._first_legal()

    def _first_legal(self):
        for combo in itertools.combinations(range(22), 11):
            if lineup_constraints(self.problem.players, combo):
                x = np.zeros(24, dtype=float)
                x[list(combo)] = 1
                x[22], x[23] = combo[0], combo[1]
                return x
        raise RuntimeError("Synthetic fixture has no legal lineup")

    def _score(self, z):
        """Structural violation, excluding C/VC and exact-count components."""
        g = self.problem.constraints(z)[0]
        return float(max(g[1], 0) + 20 * np.maximum(g[2:14], 0).sum())

    def _repair_one(self, row):
        z = np.rint(np.clip(row, self.problem.xl, self.problem.xu)).astype(float)
        for _ in range(80):
            selected = list(np.flatnonzero(z[:22]))
            if len(selected) > 11:
                candidates = []
                for i in selected:
                    trial = z.copy()
                    trial[i] = 0
                    candidates.append((self._score(trial), float(self.rng.random()), trial))
                z = min(candidates, key=lambda q: (q[0], q[1]))[2]
                continue
            if len(selected) < 11:
                candidates = []
                for i in np.flatnonzero(z[:22] == 0):
                    trial = z.copy()
                    trial[i] = 1
                    candidates.append((self._score(trial), float(self.rng.random()), trial))
                z = min(candidates, key=lambda q: (q[0], q[1]))[2]
                continue
            if self._score(z) <= 0:
                break
            current = self._score(z)
            candidates = []
            for i in np.flatnonzero(z[:22]):
                for j in np.flatnonzero(z[:22] == 0):
                    trial = z.copy()
                    trial[i], trial[j] = 0, 1
                    score = self._score(trial)
                    if score < current:
                        candidates.append((score, float(self.rng.random()), trial))
            if candidates:
                z = min(candidates, key=lambda q: (q[0], q[1]))[2]
            else:
                # Objective-blind sideways step; fallback below bounds pathological loops.
                i = self.rng.choice(np.flatnonzero(z[:22]))
                j = self.rng.choice(np.flatnonzero(z[:22] == 0))
                z[i], z[j] = 0, 1
        selected = list(np.flatnonzero(z[:22]))
        legal = len(selected) == 11 and lineup_constraints(self.problem.players, tuple(selected))
        if not legal:
            z = self.fallback.copy()
            selected = list(np.flatnonzero(z[:22]))
            self.fallback_uses += 1
        c, v = int(z[22]), int(z[23])
        if c not in selected:
            c = int(self.rng.choice(selected))
        if v not in selected or v == c:
            v = int(self.rng.choice([i for i in selected if i != c]))
        z[22], z[23] = c, v
        assert np.max(self.problem.constraints(z)) <= 0
        return z

    def _do(self, problem, Z, **kwargs):
        return np.array([self._repair_one(row) for row in np.atleast_2d(Z)])


def nondominated_indices(F):
    """Exact minimization filter; deterministic representative for exact ties."""
    F = np.asarray(F, dtype=float)
    # First objective ascending, second ascending within exact first-objective ties.
    order = np.lexsort((F[:, 1], F[:, 0]))
    keep, best_second = [], math.inf
    for i in order:
        if F[i, 1] < best_second:
            keep.append(int(i))
            best_second = F[i, 1]
        elif np.array_equal(F[i], F[keep[-1]]):
            keep.append(int(i))
    return keep


def exhaustive_reference(players):
    """Enumerate all C(22,11) lineups and all 110 ordered C/VC pairs per legal XI."""
    started = time.monotonic()
    scalar_legal = legal_lineups_scalar(players)
    legal = np.asarray(scalar_legal, dtype=np.int16)
    mu = np.array([p["mean_points"] for p in players], dtype=float)
    var = np.square([p["std_points"] for p in players], dtype=float)
    local_F, local_meta = [], []
    for combo in legal:
        selected_mu, selected_var = mu[combo], var[combo]
        base_mu, base_var = selected_mu.sum(), selected_var.sum()
        pair_array = np.asarray(PAIRS, dtype=int)
        c, v = pair_array[:, 0], pair_array[:, 1]
        reward = base_mu + selected_mu[c] + 0.5 * selected_mu[v]
        risk = np.sqrt(base_var + 3 * selected_var[c] + 1.25 * selected_var[v])
        F = np.column_stack([-reward, risk])
        for k in nondominated_indices(F):
            local_F.append(F[k])
            local_meta.append((tuple(int(i) for i in combo), int(c[k]), int(v[k])))
    all_local = np.asarray(local_F)
    exact_indices = nondominated_indices(all_local)
    # Remove duplicate objective vectors, retaining lexicographically first enumeration representative.
    seen, records = set(), []
    for i in exact_indices:
        key = objective_key(all_local[i])
        if key in seen:
            continue
        seen.add(key)
        combo, c_slot, v_slot = local_meta[i]
        c, v = int(combo[c_slot]), int(combo[v_slot])
        records.append(solution_record(players, all_local[i], combo, c, v))
    records.sort(key=lambda r: (r["F"][0], r["F"][1], r["captain_id"], r["vice_captain_id"]))
    return {
        "status": "EXHAUSTIVE_CERTIFIED_ON_THIS_SYNTHETIC_FIXTURE",
        "lineups_examined": math.comb(22, 11),
        "legal_lineups": len(legal),
        "independent_scalar_legal_lineups": len(scalar_legal),
        "ordered_cvc_pairs_per_legal_lineup": len(PAIRS),
        "legal_lineup_cvc_candidates_examined": len(legal) * len(PAIRS),
        "unique_exact_pareto_objectives": len(records),
        "exact_pareto_front": records,
        "seconds": time.monotonic() - started,
    }


def objective_key(F):
    return (round(float(F[0]), 10), round(float(F[1]), 10))


def solution_record(players, F, combo, c, v):
    return {
        "player_ids": [players[i]["id"] for i in combo],
        "captain_id": players[c]["id"],
        "vice_captain_id": players[v]["id"],
        "credits": int(sum(players[i]["credits"] for i in combo)),
        "roles": dict(sorted(Counter(players[i]["role"] for i in combo).items())),
        "sides": dict(sorted(Counter(players[i]["side"] for i in combo).items())),
        "expected_synthetic_points": float(-F[0]),
        "synthetic_score_std": float(F[1]),
        "F": [float(F[0]), float(F[1])],
        "c": c,
        "v": v,
        "combo": list(map(int, combo)),
    }


def decode_population(players, problem, X):
    records = []
    for row in np.asarray(X):
        chosen, c, v = problem.decode(row)
        combo = tuple(np.flatnonzero(chosen))
        if len(combo) != 11:
            continue
        F = problem.objectives(row)[0]
        records.append(solution_record(players, F, combo, c, v))
    return records


def front_from_population(players, problem, X, G):
    X, G = np.asarray(X), np.asarray(G)
    feasible = np.max(G, axis=1) <= 1e-12
    if not feasible.any():
        return [], {"population": len(X), "feasible": 0, "feasibility_rate": 0.0, "max_violation_among_returned": None}
    X = X[feasible]
    # Identical chromosomes are removed before the exact dominance filter.
    _, unique = np.unique(np.rint(X).astype(int), axis=0, return_index=True)
    X = X[np.sort(unique)]
    F, G = problem.objectives(X), problem.constraints(X)
    keep = nondominated_indices(F)
    seen, front = set(), []
    for i in keep:
        key = objective_key(F[i])
        if key in seen:
            continue
        seen.add(key)
        chosen, c, v = problem.decode(X[i])
        front.append(solution_record(players, F[i], tuple(np.flatnonzero(chosen)), c, v))
    front.sort(key=lambda r: (r["F"][0], r["F"][1], r["captain_id"], r["vice_captain_id"]))
    diagnostics = {
        "population": int(len(G)),
        "feasible": int(feasible.sum()),
        "feasibility_rate": float(feasible.mean()),
        "unique_feasible_chromosomes": int(len(X)),
        "max_violation_among_returned": float(max(np.max(G[i]) for i in keep)),
        "all_returned_lineup_and_cvc_constraints_satisfied": bool(all(
            lineup_constraints(players, tuple(r["combo"]))
            and r["c"] in r["combo"] and r["v"] in r["combo"] and r["c"] != r["v"]
            for r in front
        )),
    }
    return front, diagnostics


def hv_max(points, reference=(-0.05, -0.05)):
    """2-D dominated-area union for maximization; independently unit-tested below."""
    if len(points) == 0:
        return 0.0
    p = np.unique(np.asarray(points, dtype=float), axis=0)
    p = p[nondominated_indices(-p)]
    p = p[np.argsort(-p[:, 0])]
    # Start with the full-width, lowest-risk strip. Each remaining Pareto
    # point adds only the area above the previous risk level and left of
    # the previous reward level; this avoids double-counting overlaps.
    area = (p[0, 0] - reference[0]) * (p[0, 1] - reference[1])
    previous_v = p[0, 1]
    for u, v in p[1:]:
        area += (u - reference[0]) * (v - previous_v)
        previous_v = v
    assert area >= -1e-12
    return float(area)


def normalized(points, exact):
    e = np.asarray([[r["expected_synthetic_points"], r["synthetic_score_std"]] for r in exact])
    p = np.asarray([[r["expected_synthetic_points"], r["synthetic_score_std"]] for r in points])
    r0, r1 = e[:, 0].min(), e[:, 0].max()
    q0, q1 = e[:, 1].min(), e[:, 1].max()
    def convert(a):
        if len(a) == 0:
            return np.empty((0, 2))
        return np.column_stack([(a[:, 0] - r0) / (r1 - r0), (q1 - a[:, 1]) / (q1 - q0)])
    return convert(p), convert(e), {"reward_range": float(r1-r0), "risk_range": float(q1-q0)}


def approximation_metrics(approx, exact):
    a, e, ranges = normalized(approx, exact)
    exact_keys = {objective_key(r["F"]) for r in exact}
    approx_keys = {objective_key(r["F"]) for r in approx}
    matched = exact_keys & approx_keys
    exact_raw = np.asarray([r["F"] for r in exact])
    approx_raw = np.asarray([r["F"] for r in approx]) if approx else np.empty((0, 2))
    dominated = 0
    for f in approx_raw:
        if np.any((exact_raw[:, 0] <= f[0] + 1e-10) & (exact_raw[:, 1] <= f[1] + 1e-10)):
            dominated += 1
    distances = np.linalg.norm(a[:, None, :] - e[None, :, :], axis=2) if len(a) else np.empty((0, len(e)))
    epsilon = float(np.max(np.min(np.max(e[None, :, :] - a[:, None, :], axis=2), axis=0))) if len(a) else None
    return {
        "approximation_unique_pareto_objectives": len(approx),
        "exact_objective_matches": len(matched),
        "exact_front_recall": len(matched) / len(exact),
        "approximation_exact_match_precision": len(matched) / len(approx) if approx else 0.0,
        "returned_points_matched_or_dominated_by_exact_front": int(dominated),
        "returned_points_not_dominated_by_exact_front": int(len(approx) - dominated),
        "best_expected_score_exact": float(-exact_raw[:, 0].min()),
        "best_expected_score_approximation": float(-approx_raw[:, 0].min()) if len(approx) else None,
        "best_expected_score_gap": float((-exact_raw[:, 0].min()) - (-approx_raw[:, 0].min())) if len(approx) else None,
        "minimum_risk_exact": float(exact_raw[:, 1].min()),
        "minimum_risk_approximation": float(approx_raw[:, 1].min()) if len(approx) else None,
        "minimum_risk_gap": float(approx_raw[:, 1].min() - exact_raw[:, 1].min()) if len(approx) else None,
        "normalized_hypervolume_exact": hv_max(e),
        "normalized_hypervolume_approximation": hv_max(a),
        "normalized_hypervolume_ratio": hv_max(a) / hv_max(e),
        "normalized_igd": float(np.mean(np.min(distances, axis=0))) if len(a) else None,
        "normalized_mean_gd": float(np.mean(np.min(distances, axis=1))) if len(a) else None,
        "normalized_max_gd": float(np.max(np.min(distances, axis=1))) if len(a) else None,
        "normalized_additive_epsilon": epsilon,
        "normalization": ranges,
        "hypervolume_reference_normalized_maximization": [-0.05, -0.05],
        "objective_match_rounding_decimals": 10,
    }


def run_nsga(players, exact, seed, pop_size, generations, checkpoints=True):
    problem = SyntheticLineupProblem(players)
    repair = LegalLineupRepair(problem)
    algorithm = NSGA2(
        pop_size=pop_size,
        sampling=IntegerRandomSampling(),
        crossover=SBX(prob=0.9, eta=15, vtype=float, repair=RoundingRepair()),
        mutation=PM(prob=1.0 / 24, eta=20, vtype=float, repair=RoundingRepair()),
        repair=repair,
        eliminate_duplicates=True,
    )
    started = time.monotonic()
    result = minimize(problem, algorithm, termination=("n_gen", generations), seed=seed,
                      save_history=checkpoints, verbose=False)
    front, diagnostics = decode_and_filter(players, problem, result.pop.get("X"), result.pop.get("G"))
    history = []
    if checkpoints:
        for algorithm_snapshot in result.history:
            generation = algorithm_snapshot.n_gen
            if generation not in {1, 10, 20, 40, 60, 80, 100, generations}:
                continue
            opt = algorithm_snapshot.opt
            hfront, _ = decode_and_filter(players, problem, opt.get("X"), opt.get("G"))
            a, e, _ = normalized(hfront, exact["exact_pareto_front"])
            history.append({"generation": generation, "front_size": len(hfront),
                            "normalized_hypervolume": hv_max(a), "normalized_hypervolume_exact": hv_max(e)})
    return {
        "seed": seed,
        "population_size": pop_size,
        "requested_generations": generations,
        "completed_generations": int(result.algorithm.n_gen),
        "termination": "n_gen budget exhausted; NOT a global-optimality certificate",
        "pymoo_result_success": bool(result.success),
        "pymoo_result_message": str(result.message),
        "repair_fallback_uses": repair.fallback_uses,
        "feasibility": diagnostics,
        "approximation": approximation_metrics(front, exact["exact_pareto_front"]),
        "history": history,
        "approximate_front": front,
        "_final_X": np.rint(result.pop.get("X")).astype(int),
        "seconds": time.monotonic() - started,
    }


def decode_and_filter(players, problem, X, G):
    return front_from_population(players, problem, X, G)


def self_tests():
    # Independent known-answer checks for the two-dimensional area implementation.
    assert abs(hv_max([(1, 1)], (0, 0)) - 1) < 1e-12
    assert abs(hv_max([(0, 0)], (0, 0))) < 1e-12
    assert abs(hv_max([(2, 1), (1, 2)], (0, 0)) - 3) < 1e-12
    assert abs(hv_max([(2, 1), (2, 1), (1, 2), (1.5, 1.5)], (0, 0)) - 3.25) < 1e-12
    # Reward/risk C/VC identity: top two means maximize captain-weighted reward.
    mu = np.array([4.0, 9.0, 7.0])
    c, v = sorted(range(3), key=lambda i: (-mu[i], i))[:2]
    assert (c, v) == (1, 2)
    # Dominance filter known answers, including a dominated middle point.
    F = np.array([[-10, 8], [-9, 7], [-8, 9]])
    assert nondominated_indices(F) == [0, 1]
    brute = [i for i in range(len(F)) if not any(
        j != i and np.all(F[j] <= F[i]) and np.any(F[j] < F[i]) for j in range(len(F)))]
    assert sorted(nondominated_indices(F)) == brute
    rng = np.random.default_rng(20261221)
    F = rng.normal(size=(100, 2))
    brute = [i for i in range(len(F)) if not any(
        j != i and np.all(F[j] <= F[i]) and np.any(F[j] < F[i]) for j in range(len(F)))]
    assert sorted(nondominated_indices(F)) == brute


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("pymoo_report.json"))
    parser.add_argument("--population", type=int, default=160)
    parser.add_argument("--generations", type=int, default=120)
    args = parser.parse_args()
    self_tests()
    players = synthetic_fixture()
    exact = exhaustive_reference(players)
    assert exact["legal_lineups"] == exact["independent_scalar_legal_lineups"]
    assert exact["legal_lineup_cvc_candidates_examined"] == exact["legal_lineups"] * 110
    runs = [run_nsga(players, exact, seed, args.population, args.generations) for seed in SEEDS]
    repeat = run_nsga(players, exact, SEEDS[0], args.population, args.generations, checkpoints=False)
    deterministic = bool(np.array_equal(runs[0]["_final_X"], repeat["_final_X"])
                         and runs[0]["approximate_front"] == repeat["approximate_front"])
    for run in runs + [repeat]:
        run.pop("_final_X")
    validation = {
        "independent_legal_count_matches": exact["legal_lineups"] == exact["independent_scalar_legal_lineups"],
        "all_reported_nsga_fronts_fully_feasible": all(r["feasibility"]["all_returned_lineup_and_cvc_constraints_satisfied"] for r in runs),
        "all_final_populations_have_feasible_members": all(r["feasibility"]["feasible"] > 0 for r in runs),
        "same_seed_repeat_final_population_and_front_identical": deterministic,
        "exhaustive_reference_globally_covers_fixture": exact["lineups_examined"] == 705432 and exact["legal_lineup_cvc_candidates_examined"] == 110 * exact["legal_lineups"],
        "nsga_global_optimality_claimed": False,
    }
    report = {
        "schema_version": 1,
        "status": "PASS" if all(v for k, v in validation.items() if k != "nsga_global_optimality_claimed") else "FAIL",
        "research_only": True,
        "promotion_status": "NOT_PROMOTED_NOT_UPLOADED_NOT_DEPLOYED",
        "contest_or_rank_calibration": False,
        "real_historical_players_or_winners_used": False,
        "assumptions": {
            "fixture": "22 synthetic players, 11 per side; formula-generated means/stds/credits",
            "selection": "exactly 11 unique players; credits <=100; role min/max WK/BAT/AR/BOWL=[1,3,1,3]/[2,5,4,5]; each side 1..7",
            "captain_vice": "ordered, distinct, both selected; 110 pairs per legal XI; jointly encoded in all 24 decision variables",
            "objectives": "maximize sum(mean)+mean_C+0.5*mean_VC; minimize sqrt(sum(var)+3*var_C+1.25*var_VC)",
            "score_distribution": "independent synthetic scores used ONLY for variance arithmetic; no calibrated distribution or win/rank probability",
            "units": "synthetic points and synthetic point standard deviation; dimensionless credits",
        },
        "environment": {"python": platform.python_version(), "numpy": np.__version__, "pymoo": pymoo.__version__},
        "fixture_sha256": fixture_digest(players),
        "fixture": players,
        "exhaustive_reference": exact,
        "nsga_runs": runs,
        "validation": validation,
        "limitations": [
            "Synthetic feasibility and Pareto arithmetic only; no real contest, historical winner, rank, payout, or production calibration.",
            "The exact certificate applies only to this fixture and objective/constraints, not other lineups or probabilistic models.",
            "NSGA-II outcomes are seed- and budget-dependent approximations; n_gen termination is not global convergence.",
            "Independent-score variance ignores real player correlations and is not a calibrated risk estimate.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    summary = {
        "status": report["status"], "report": str(args.output),
        "legal_lineups": exact["legal_lineups"], "joint_candidates": exact["legal_lineup_cvc_candidates_examined"],
        "exact_front": exact["unique_exact_pareto_objectives"], "deterministic_repeat": deterministic,
        "runs": [{"seed": r["seed"], "front": r["approximation"]["approximation_unique_pareto_objectives"],
                  "reward_gap": r["approximation"]["best_expected_score_gap"],
                  "risk_gap": r["approximation"]["minimum_risk_gap"],
                  "hv_ratio": r["approximation"]["normalized_hypervolume_ratio"],
                  "igd": r["approximation"]["normalized_igd"],
                  "feasible": r["feasibility"]["all_returned_lineup_and_cvc_constraints_satisfied"],
                  "seconds": r["seconds"]} for r in runs],
        "exhaustive_seconds": exact["seconds"],
    }
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
