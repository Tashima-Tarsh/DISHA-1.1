"""Native, evidence-driven research methods for cricket matchday.

These are bounded independent implementations, not reproductions of named
papers, calibrated contest ranks, or a substitute for missing evidence.
"""
import math
import numpy as np


def _integer(value, lo, hi, name):
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"{name} must be an integer in {lo}..{hi}")
    return value


def _distribution(values):
    p = np.asarray(values, dtype=float)
    if (p.shape != (9,) or not np.isfinite(p).all() or (p < 0).any()
            or not np.isclose(p.sum(), 1, atol=1e-7)):
        raise ValueError("Nine-event probability distribution required")
    return p / p.sum()


def chase_mdp(actions, *, balls_remaining, runs_required, wickets_remaining,
              free_hit=False, objective="minimize_chase"):
    """Finite-horizon Bellman recursion on runs, legal balls, wickets, free hit.

    Each action has regular/free-hit probabilities in the simulator's exact
    event ordering. Wides and no-balls score one without consuming a ball;
    no-ball sets free hit and wide preserves it. Legal deliveries clear it.
    Action probabilities are held fixed; selection/rotation/phase constraints
    outside the supplied action set are not inferred.
    """
    b = _integer(balls_remaining, 0, 120, "balls_remaining")
    r = _integer(runs_required, 0, 300, "runs_required")
    w = _integer(wickets_remaining, 0, 10, "wickets_remaining")
    if type(free_hit) is not bool or objective not in ("minimize_chase", "maximize_chase"):
        raise ValueError("Invalid tactical objective/free hit")
    if not isinstance(actions, dict) or not 1 <= len(actions) <= 6:
        raise ValueError("One to six eligible actions required")
    ids = list(actions)
    if any(not isinstance(k, str) or not k or len(k) > 128 for k in ids):
        raise ValueError("Invalid tactical action identity")
    p = np.stack([np.stack([_distribution(actions[k]["regular"]),
                            _distribution(actions[k]["free_hit"])]) for k in ids])
    if np.any(p[:, 1, 6] > 1e-10):
        raise ValueError("Credited wicket cannot occur on a free hit")
    # Absorbing target reached even on last ball/wicket.
    dp = np.zeros((b + 1, w + 1, r + 1, 2), dtype=float)
    dp[:, :, 0, :] = 1.0
    first_action = np.full(len(ids), float(r == 0))
    reduce = np.min if objective == "minimize_chase" else np.max
    # Vectorize all remaining wickets/actions within each balls/runs state.
    for balls in range(1, b + 1):
        prev = dp[balls - 1]
        cur = dp[balls]
        for need in range(1, r + 1):
            v = np.stack([prev[1:, max(0, need - runs), 0] for runs in (0, 1, 2, 3, 4, 6)], axis=-1)
            for hit in (0, 1):
                q = v @ p[:, hit, :6].T
                q += prev[:-1, need, 0, None] * p[None, :, hit, 6]
                q += cur[1:, need-1, hit, None] * p[None, :, hit, 7]
                q += cur[1:, need-1, 1, None] * p[None, :, hit, 8]
                cur[1:, need, hit] = reduce(q, axis=1)
                if balls == b and need == r and hit == int(free_hit) and w:
                    first_action = q[-1]
    selected = None if not b or not r or not w else ids[int(np.argmin(first_action) if objective == "minimize_chase" else np.argmax(first_action))]
    return {"method": "FINITE_HORIZON_MARKOV_DECISION_RESEARCH",
            "objective": objective, "chase_probability_conditional": float(dp[b, w, r, int(free_hit)]),
            "action_values": {k: float(v) for k, v in zip(ids, first_action)},
            "selected_action": selected, "research_only": True, "calibrated": False,
            "limitations": ["Fixed action-specific probabilities in the supplied phase",
                            "No inferred bowling quota, batter rotation or compound events",
                            "Not a validated match-result probability"]}


def tactics(model, state, *, venue=None):
    """Use actual model distributions for eligible supplied batter/bowler actions."""
    required = {"batter_id", "bowler_ids", "phase", "balls_remaining", "runs_required",
                "wickets_remaining", "free_hit", "objective"}
    if not isinstance(state, dict) or set(state) != required:
        raise ValueError("Exact tactical state fields required")
    ids = state["bowler_ids"]
    if (not isinstance(ids, list) or not 1 <= len(ids) <= 6
            or any(not isinstance(x, str) or not x for x in ids) or len(set(ids)) != len(ids)):
        raise ValueError("Distinct eligible bowler IDs required")
    batter = state["batter_id"]
    if not isinstance(batter, str) or not batter:
        raise ValueError("Canonical batter ID required")
    model.require_coverage([batter], ids)
    actions = {bowler: {key: model(batter_id=batter, bowler_id=bowler, phase=state["phase"],
                                            free_hit=hit, venue=venue, innings=2).tolist()
                        for key, hit in (("regular", False), ("free_hit", True))}
               for bowler in ids}
    return chase_mdp(actions, **{k: state[k] for k in required - {"batter_id", "bowler_ids", "phase"}})


def dirichlet_posterior(counts, alpha):
    """Posterior predictive probabilities from actual caller-provided counts."""
    c, a = np.asarray(counts, dtype=float), np.asarray(alpha, dtype=float)
    if (c.ndim != 1 or not 2 <= c.size <= 100 or a.shape != c.shape
            or not np.isfinite(c).all() or not np.isfinite(a).all()
            or (c < 0).any() or not np.equal(c, np.floor(c)).all() or (a <= 0).any()):
        raise ValueError("Aligned observed integer counts and positive prior required")
    posterior = a + c
    return {"posterior_alpha": posterior.tolist(), "predictive_probability": (posterior / posterior.sum()).tolist(),
            "observations": int(c.sum()), "research_only": True, "contest_calibrated": False}


def importance_sampling(indicators, likelihood_ratios):
    """Unnormalized estimator given explicit proposal/target density ratios."""
    x, w = np.asarray(indicators, dtype=float), np.asarray(likelihood_ratios, dtype=float)
    if (x.ndim != 1 or not 2 <= len(x) <= 10000 or w.shape != x.shape
            or not np.isfinite(w).all() or (w < 0).any()
            or not np.isin(x, [0., 1.]).all() or not w.sum() > 0 or not np.isfinite(w @ w)):
        raise ValueError("Aligned event indicators and nonnegative density ratios required")
    z = x * w
    return {"estimate": float(z.mean()), "standard_error": float(z.std(ddof=1) / math.sqrt(len(z))),
            "effective_sample_size": float(w.sum()**2 / (w @ w)),
            "samples": len(x), "research_only": True, "calibrated": False,
            "scope": "Caller-provided densities; no synthetic contest field or verified rank odds"}


def specialists(report):
    """Cooperating deterministic research specialists on the actual joint draws.

    Evidence, expectation, tail, dependency and consensus specialists consume
    one aligned simulation. No independent LLM forecast or invented ownership.
    Consensus uses non-dominance rather than invented score weights.
    """
    ids = report.get("player_ids")
    if (not isinstance(ids, list) or len(ids) != 22 or len(set(ids)) != 22):
        raise ValueError("Aligned 22-player simulation required")
    x = np.asarray(report.get("joint_samples"), dtype=float)
    if (x.ndim != 2 or x.shape[1] != len(ids) or not 2 <= len(x) <= 1000
            or not np.isfinite(x).all()):
        raise ValueError("Finite joint player samples required")
    lo, hi = np.quantile(x, [0.1, 0.9], axis=0)
    mean = x.mean(axis=0)
    covariance = np.cov(x, rowvar=False)
    features = np.stack([mean, lo, hi], axis=1)
    non_dominated = [pid for i, pid in enumerate(ids)
                     if not any(np.all(features[j] >= features[i]) and np.any(features[j] > features[i])
                                for j in range(len(ids)) if i != j)]
    return {"method": "NATIVE_MULTI_SPECIALIST_RESEARCH", "samples": len(x),
            "evidence_agent": {"coverage": report.get("coverage"), "audited_innings": report.get("audited_innings")},
            "expectation_agent": {"means": dict(zip(ids, mean.tolist()))},
            "tail_agent": {"p10": dict(zip(ids, lo.tolist())), "p90": dict(zip(ids, hi.tolist()))},
            "dependency_agent": {"player_ids": ids, "covariance": covariance.tolist()},
            "consensus_agent": {"pareto_nondominated_players": non_dominated,
                                "basis": "maximize mean, p10, p90 without fabricated ownership"},
            "research_only": True, "trained_multi_agent_model": False,
            "rank_probability": None}


def weather(request):
    from gl_engine.providers.open_meteo import OpenMeteoAdapter
    if not isinstance(request, dict):
        raise ValueError("Weather request required")
    mode = request.get("mode")
    params = {k: v for k, v in request.items() if k != "mode"}
    adapter = OpenMeteoAdapter(timeout=7)
    if mode == "historical_weather" and set(params) == {"latitude", "longitude", "start_date", "end_date"}:
        return adapter.historical_weather(**params)
    if mode == "single_run" and set(params) == {"latitude", "longitude", "run", "published_before"}:
        return adapter.single_run(**params)
    raise ValueError("Exact historical_weather or cutoff-safe single_run weather inputs required")
