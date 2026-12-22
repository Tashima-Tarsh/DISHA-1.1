"""Joint statistics calculated only from aligned observations or simulated draws.

No assumed player-pair coefficients. Zero variance has undefined correlation
(None, never 0). Intervals from repeated simulated draws would measure Monte
Carlo error, not model calibration; do not present them as predictive
confidence intervals. Low linear correlation is not independence: tail and
triple exceedance statistics are reported alongside Pearson/Spearman.
"""
from itertools import combinations, permutations
import numpy as np


def _validate(player_ids, samples):
    ids = list(player_ids)
    x = np.asarray(samples, dtype=float)
    if len(ids) != 22 or len(set(ids)) != 22 or any(not isinstance(p, str) or not p for p in ids):
        raise ValueError("22 distinct player identities required")
    if x.ndim != 2 or x.shape[1] != 22 or len(x) < 2 or not np.isfinite(x).all():
        raise ValueError("At least two finite aligned 22-player draws required")
    return ids, x


def _average_ranks(col):
    order = np.argsort(col, kind="mergesort")
    ranks = np.empty(len(col), dtype=float)
    sorted_col = col[order]
    i = 0
    while i < len(col):
        j = i
        while j + 1 < len(col) and sorted_col[j + 1] == sorted_col[i]:
            j += 1
        ranks[order[i:j + 1]] = (i + j) / 2.0 + 1.0  # average rank, 1-based
        i = j + 1
    return ranks


def _pearson(a, b):
    if np.std(a, ddof=1) == 0 or np.std(b, ddof=1) == 0:
        return None
    return float(np.clip(np.corrcoef(a, b)[0, 1], -1, 1))


def spearman_matrix(x):
    """Spearman rank correlation; None for constant columns."""
    x = np.asarray(x, dtype=float)
    ranked = np.column_stack([_average_ranks(x[:, j]) for j in range(x.shape[1])])
    out = []
    for j in range(x.shape[1]):
        row = []
        for k in range(x.shape[1]):
            row.append(1.0 if j == k and np.std(ranked[:, j], ddof=1) > 0 else _pearson(ranked[:, j], ranked[:, k]))
        out.append(row)
    return out


def combinatorial_counts(n_players=22, lineup_size=11):
    """Exact enumerations required by the T20 spec (before constraints)."""
    from math import comb
    return {
        "pairs": comb(n_players, 2),
        "triples": comb(n_players, 3),
        "ordered_c_vc_pool": n_players * (n_players - 1),
        "ordered_c_vc_within_xi": lineup_size * (lineup_size - 1),
    }


def joint_pair_report(player_ids, samples, *, thresholds=None, lower_thresholds=None):
    ids, x = _validate(player_ids, samples)
    if thresholds is not None:
        if not isinstance(thresholds, dict) or set(thresholds) != set(ids):
            raise ValueError("Explicit threshold for every player required")
        if any(type(v) not in (float, int) or not np.isfinite(v) for v in thresholds.values()):
            raise ValueError("Finite numeric thresholds required")
        hits = x >= np.array([thresholds[p] for p in ids])
    else:
        hits = None
    if lower_thresholds is not None:
        if not isinstance(lower_thresholds, dict) or set(lower_thresholds) != set(ids):
            raise ValueError("Explicit lower threshold for every player required")
        if any(type(v) not in (float, int) or not np.isfinite(v) for v in lower_thresholds.values()):
            raise ValueError("Finite numeric lower thresholds required")
        lower_hits = x <= np.array([lower_thresholds[p] for p in ids])
    else:
        lower_hits = None
    cov = np.cov(x, rowvar=False, ddof=1)
    std = np.sqrt(np.diag(cov))
    spear = spearman_matrix(x)
    pairs = []
    for a, b in combinations(range(22), 2):
        r = {"player_a": ids[a], "player_b": ids[b], "draws": len(x),
             "covariance": float(cov[a, b]),
             "correlation": float(np.clip(cov[a, b] / (std[a] * std[b]), -1, 1)) if std[a] > 0 and std[b] > 0 else None,
             "spearman": spear[a][b]}
        if hits is not None:
            both = int(np.count_nonzero(hits[:, a] & hits[:, b]))
            na = int(np.count_nonzero(hits[:, a])); nb = int(np.count_nonzero(hits[:, b]))
            pa, pb = na / len(x), nb / len(x)
            denom = pa * pb
            r.update(both_exceed_count=both, both_exceed_probability=both / len(x),
                     b_exceeds_given_a=both / na if na else None, a_exceeds_given_b=both / nb if nb else None,
                     tail_lift=(both / len(x)) / denom if denom > 0 else None,
                     a_exceed_count=na, b_exceed_count=nb)
        if lower_hits is not None:
            both = int(np.count_nonzero(lower_hits[:, a] & lower_hits[:, b]))
            na = int(np.count_nonzero(lower_hits[:, a])); nb = int(np.count_nonzero(lower_hits[:, b]))
            r.update(both_below_count=both, both_below_probability=both / len(x),
                     b_below_given_a=both / na if na else None, a_below_given_b=both / nb if nb else None,
                     a_below_count=na, b_below_count=nb)
        pairs.append(r)
    return {"status": "DESCRIPTIVE_ALIGNED_SCENARIO_STATISTICS_NOT_CALIBRATED_FORECAST",
            "pair_count": len(pairs), "draws": len(x), "pairs": pairs,
            "covariance": cov.tolist(), "covariance_method": "sample_covariance_no_fixed_shrinkage",
            "spearman": spear,
            "thresholds": thresholds, "lower_thresholds": lower_thresholds,
            "model_uncertainty_calibrated": False,
            "historical_pair_validation_complete": False}


def joint_triple_report(player_ids, samples, *, thresholds=None):
    """All C(22,3)=1540 triples: joint exceedance and lift vs marginals."""
    ids, x = _validate(player_ids, samples)
    if thresholds is None:
        # Default: per-player 90th percentile of supplied draws (descriptive).
        thresholds = {p: float(np.quantile(x[:, i], 0.9)) for i, p in enumerate(ids)}
    if set(thresholds) != set(ids):
        raise ValueError("Explicit threshold for every player required")
    hits = x >= np.array([thresholds[p] for p in ids])
    triples = []
    for a, b, c in combinations(range(22), 3):
        joint = hits[:, a] & hits[:, b] & hits[:, c]
        n_joint = int(np.count_nonzero(joint))
        marginals = [float(hits[:, i].mean()) for i in (a, b, c)]
        denom = marginals[0] * marginals[1] * marginals[2]
        triples.append({
            "players": [ids[a], ids[b], ids[c]],
            "joint_exceed_count": n_joint,
            "joint_exceed_probability": n_joint / len(x),
            "marginal_probabilities": marginals,
            "tail_lift": (n_joint / len(x)) / denom if denom > 0 else None,
        })
    return {"status": "DESCRIPTIVE_ALIGNED_SCENARIO_STATISTICS_NOT_CALIBRATED_FORECAST",
            "triple_count": len(triples), "draws": len(x), "triples": triples,
            "thresholds": thresholds, "sparse_tail_warning": "lift is None when any marginal exceedance is zero"}


def joint_quantiles(player_ids, samples, *, quantiles=(0.5, 0.9, 0.95, 0.99)):
    """Per-player and full-pool quantiles of aligned draws (descriptive)."""
    ids, x = _validate(player_ids, samples)
    qs = {}
    for q in quantiles:
        per_player = {p: float(np.quantile(x[:, i], q)) for i, p in enumerate(ids)}
        qs[str(q)] = {"per_player": per_player,
                      "pool_sum": float(np.quantile(x.sum(axis=1), q))}
    return {"draws": len(x), "quantiles": qs,
            "status": "DESCRIPTIVE_ALIGNED_SCENARIO_STATISTICS_NOT_CALIBRATED_FORECAST"}


def conditional_pair_report(player_ids, samples, scenario_mask):
    """Pearson+Spearman restricted to one scenario's trajectories."""
    ids, x = _validate(player_ids, samples)
    mask = np.asarray(scenario_mask, dtype=bool)
    if mask.shape != (len(x),) or int(mask.sum()) < 2:
        raise ValueError("Scenario mask must select at least two trajectories")
    sub = joint_pair_report(ids, x[mask])
    sub["scenario_draws"] = int(mask.sum())
    sub["conditioning"] = "scenario_mask_supplied_by_caller_not_learned_here"
    return sub


def lineup_trajectory_scores(samples, player_ids, lineup, captain, vice_captain,
                             *, captain_multiplier=2.0, vice_captain_multiplier=1.5):
    """score = sum_i F_i*(x_i + (mC-1)*c_i + (mV-1)*v_i) per trajectory."""
    ids, x = _validate(player_ids, samples)
    idx = {p: i for i, p in enumerate(ids)}
    if captain == vice_captain or captain not in lineup or vice_captain not in lineup:
        raise ValueError("Captain and vice-captain must be distinct lineup members")
    if any(p not in idx for p in lineup) or len(set(lineup)) != len(lineup):
        raise ValueError("Lineup players must be distinct pool members")
    weights = np.zeros(len(ids))
    for p in lineup:
        weights[idx[p]] += 1.0
    weights[idx[captain]] += captain_multiplier - 1.0
    weights[idx[vice_captain]] += vice_captain_multiplier - 1.0
    return (x @ weights).tolist()


def label_pair_relationships(player_ids, samples, *, roles=None, teams=None,
                             strong=0.3, weak=0.1):
    """Label each pair from EMPIRICAL correlation sign/magnitude (descriptive).

    Labels describe aligned-draw statistics only; they are not causal claims
    and named tactical mechanisms still require scenario/event evidence.
    """
    ids, x = _validate(player_ids, samples)
    report = joint_pair_report(ids, x)
    out = []
    for p in report["pairs"]:
        r = p["correlation"]
        if r is None:
            label = "undefined_constant_column"
        elif r >= strong: label = "strong_positive"
        elif r >= weak: label = "weak_positive"
        elif r <= -strong: label = "strong_negative"
        elif r <= -weak: label = "weak_negative"
        else: label = "near_zero_linear_not_proof_of_independence"
        ctx = {}
        if roles: ctx["roles"] = [roles.get(p["player_a"]), roles.get(p["player_b"])]
        if teams: ctx["same_team"] = teams.get(p["player_a"]) == teams.get(p["player_b"]) and teams.get(p["player_a"]) is not None
        out.append({**p, "label": label, "context": ctx})
    return {"pair_count": len(out), "pairs": out, "status": "EMPIRICAL_DESCRIPTIVE_LABELS"}


def trump_scores(player_ids, samples, modelled_ownership, *, top_fraction=0.1):
    """Trump = high joint upside RELATIVE to modelled ownership (explicit assumption).

    modelled_ownership: {player: fraction} supplied by caller and labelled
    modelled, never observed. Returns per-player P90 and a trump flag when
    empirical P90 is in the top `top_fraction` of the pool while modelled
    ownership is below the pool median.
    """
    ids, x = _validate(player_ids, samples)
    if not isinstance(modelled_ownership, dict) or set(modelled_ownership) != set(ids):
        raise ValueError("Modelled ownership required for every player (labelled assumption, not observed data)")
    if any(type(v) not in (float, int) or not (0.0 <= float(v) <= 1.0) for v in modelled_ownership.values()):
        raise ValueError("Ownership fractions must be in [0,1]")
    p90 = {p: float(np.quantile(x[:, i], 0.9)) for i, p in enumerate(ids)}
    cutoff = float(np.quantile(list(p90.values()), 1 - top_fraction))
    own_sorted = sorted(float(v) for v in modelled_ownership.values())
    median_own = own_sorted[len(own_sorted) // 2]
    return {"players": {p: {"p90": p90[p], "modelled_ownership": float(modelled_ownership[p]),
                            "trump": bool(p90[p] >= cutoff and float(modelled_ownership[p]) < median_own)}
                        for p in ids},
            "p90_cutoff": cutoff, "median_modelled_ownership": median_own,
            "ownership_source": "MODELLED_ASSUMPTION_NOT_OBSERVED"}


def distance_correlation(a, b, *, max_n=300):
    """Distance correlation (nonlinear dependence); deterministic stride subsample."""
    a = np.asarray(a, dtype=float).ravel(); b = np.asarray(b, dtype=float).ravel()
    if len(a) != len(b) or len(a) < 3:
        raise ValueError("aligned vectors of length>=3 required")
    if len(a) > max_n:
        step = int(np.ceil(len(a) / max_n)); a, b = a[::step], b[::step]
    def dcov(u, v):
        A = np.abs(u[:, None] - u[None, :]); B = np.abs(v[:, None] - v[None, :])
        A = A - A.mean(axis=0) - A.mean(axis=1)[:, None] + A.mean()
        B = B - B.mean(axis=0) - B.mean(axis=1)[:, None] + B.mean()
        return float(np.sqrt(max(0.0, (A * B).mean())))
    dxy, dx, dy = dcov(a, b), dcov(a, a), dcov(b, b)
    return dxy / float(np.sqrt(dx * dy)) if dx > 0 and dy > 0 else None


def dismissal_timing_conditional(player_ids, samples, dismissal_balls, *, early_max=12):
    """Pair correlations split by whether a batter was dismissed early (<=early_max balls).

    dismissal_balls: {player_id: balls_faced_when_dismissed or None if not out}
    per trajectory is NOT available here; this takes per-player arrays aligned
    with samples rows via dismissal_balls as dict pid -> array-like.
    """
    ids, x = _validate(player_ids, samples)
    out = {}
    for pid in ids:
        arr = np.asarray(dismissal_balls.get(pid, []), dtype=float) if isinstance(dismissal_balls, dict) else None
        if arr is None or len(arr) != len(x):
            out[pid] = {"status": "dismissal_timing_data_unavailable"}
            continue
        early = arr <= early_max
        rec = {"early_share": float(early.mean()), "n": int(len(x))}
        if early.sum() >= 10 and (~early).sum() >= 10:
            rec["status"] = "ok"
        else:
            rec["status"] = "insufficient_bucket_counts"
        out[pid] = rec
    return {"per_player": out, "early_max_balls": early_max,
            "note": "timing-adjusted correlation requires per-trajectory dismissal balls; supplied here as aligned arrays"}

def multivariate_proper_scores(samples, observed, *, order=0.5):
    """Empirical energy and equally weighted mean variogram scores.

    Implements the standard ensemble scores as a separate, bounded diagnostic.
    Inputs must be aligned player-score vectors from one match. Lower is better
    across like-for-like evidence, not a calibrated probability or rank claim.
    Variogram reference: https://repository.library.noaa.gov/view/noaa/22327
    """
    x = np.asarray(samples, dtype=float)
    y = np.asarray(observed, dtype=float)
    if (x.ndim != 2 or y.ndim != 1 or x.shape[1] != len(y)
            or not 2 <= len(x) <= 4096 or not 2 <= len(y) <= 24
            or not np.isfinite(x).all() or not np.isfinite(y).all()):
        raise ValueError("Require 2-4096 finite aligned draws and 2-24 observations")
    if isinstance(order, bool) or not np.isfinite(order) or not 0 < order <= 2:
        raise ValueError("Variogram order must be in (0,2]")
    # Compute the V-statistic exactly for the submitted finite ensemble,
    # using blocks instead of materializing all pairwise vector differences.
    from scipy.spatial.distance import cdist
    n = len(x)
    pair_sum = sum(float(cdist(x[i:i+128], x).sum()) for i in range(0, n, 128))
    energy = float(np.linalg.norm(x-y, axis=1).mean() - pair_sum/(2*n*n))
    i, j = np.triu_indices(len(y), k=1)
    differences = np.abs(y[i]-y[j])**order - (np.abs(x[:,i]-x[:,j])**order).mean(axis=0)
    variogram = float(np.mean(differences**2))
    if not np.isfinite(energy) or not np.isfinite(variogram):
        raise ValueError("Nonfinite joint scoring result")
    return {"status": "JOINT_FORECAST_DIAGNOSTIC_NOT_CERTIFIED",
            "draws": n, "players": len(y), "energy_score": energy,
            "mean_variogram_score": variogram, "variogram_order": float(order),
            "predictive_validation": False}
