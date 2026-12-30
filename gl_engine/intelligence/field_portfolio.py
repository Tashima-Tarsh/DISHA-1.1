"""Compare single-entry and multi-entry objectives on disjoint synthetic fields."""
import numpy as np

from .generated_contest import config, generate_fields, clone_scores, rank_scores, clone_model_version
from .opponent_rank_calibration import candidate_scores, objective_score, for_candidate, transport_cutoff


def thresholds(field, samples, size, top_cutoff=10):
    """Highest score and requested rank cutoff. Reserve our own seats."""
    single, multi = [], []
    for scenario in samples:
        scores = (scenario[field.rosters].sum(axis=1) + scenario[field.captain]
                  + 0.5 * scenario[field.vice])
        for table, values in ((single, scores), (multi, scores[:len(scores)-size+1])):
            tenth = np.partition(values, -top_cutoff)[-top_cutoff] if len(values) >= top_cutoff else -np.inf
            table.append((values.max(), tenth))
    return np.array(single), np.array(multi)


def events(scores, limits):
    best = scores.max(axis=0)
    first = best >= limits[:, 0]
    alone = (best > limits[:, 0]) & ((scores == best).sum(axis=0) == 1)
    return {"sole_first": alone, "tied_first": first & ~alone,
            "top_10": best >= limits[:, 1]}


def choose(scores, masks, single, multi, size, overlap, weights, pairs=None, clone=None, rank=None, empirical=None, corrected_limits=None):
    """Greedy coverage of distinct match outcomes. Never select on audit results."""
    solos = (scores > single[:, 0]) @ weights
    tens = (scores >= single[:, 1]) @ weights
    means = scores @ weights
    index = np.arange(len(scores))
    clone_key = clone if clone is not None else np.zeros(len(scores))
    top10 = rank["top10"] if rank is not None else np.zeros(len(scores))
    top100 = rank["top100"] if rank is not None else np.zeros(len(scores))
    hist1=objective_score(empirical,"shared_first")
    hist10=objective_score(empirical,"top_10")
    hist1=hist1 if hist1 is not None else np.zeros(len(scores))
    hist10=hist10 if hist10 is not None else np.zeros(len(scores))
    corrected_tens=(scores>=corrected_limits[0][:,1])@weights if corrected_limits is not None else np.zeros(len(scores))
    solo = np.lexsort((index, -means, -top100, -top10, clone_key, -tens, -hist1, -solos))[0]
    ten = np.lexsort((index, -means, -top100, -top10, clone_key, -solos, -hist10, -corrected_tens, -tens))[0]
    picked = []
    allowed = np.ones(len(scores), dtype=bool)
    best = np.full(scores.shape[1], -np.inf)
    unique = np.zeros(scores.shape[1], dtype=bool)
    for _ in range(size):
        if not allowed.any():
            raise ValueError("No diverse shortlist left; relax overlap or expand shortlist")
        combined = np.maximum(scores, best)
        hits = (combined >= multi[:, 1]) @ weights
        corrected_hits=(combined>=corrected_limits[1][:,1])@weights if corrected_limits is not None else np.zeros(len(scores))
        # Ties between our entries count for top ten but cannot be sole wins.
        unique_best = (scores > best) | ((scores < best) & unique)
        wins = ((combined > multi[:, 0]) & unique_best) @ weights
        order = np.lexsort((index, -means, -(combined @ weights), -top100, -top10, clone_key, -wins, -hist10, -corrected_hits, -hits))
        if pairs is not None and picked:
            fresh = ~np.isin(pairs, pairs[picked])
            if (allowed & fresh).any():
                order = order[fresh[order]]
        i = order[allowed[order]][0]
        picked.append(i)
        unique = unique_best[i]
        best = combined[i]
        allowed &= (masks @ masks[i]) <= overlap
    return {"solo_first": [solo], "top_10": [ten], "portfolio": picked}


def venue_weights(totals, history):
    """Post-stratify each block separately. Never invent unsupported high scores."""
    def bands(values):
        x = np.asarray(values, float)
        if x.ndim != 1 or not len(x) or not np.isfinite(x).all() or (x < 0).any():
            raise ValueError("Invalid first innings totals")
        return np.digitize(x, [171, 201])

    index = bands(totals)
    target = np.bincount(bands(history), minlength=3) / len(history)
    observed = np.bincount(index, minlength=3)
    if np.any((target > 0) & (observed == 0)):
        raise ValueError("No simulated support for venue band; increase simulations")
    return target[index] / observed[index]


def compare(rows, rules, request, candidates, selection, audit, options, pairs, mass):
    spots, seed = config(request)
    if not isinstance(options, dict) or set(options) - {"venue_sensitivity"} != {"size", "max_overlap"}:
        raise ValueError("Supply size and max_overlap")
    size, overlap = options["size"], options["max_overlap"]
    if type(size) is not int or not 1 <= size <= 20 or spots <= size:
        raise ValueError("Invalid portfolio size")
    if type(overlap) is not int or not 0 <= overlap <= 10:
        raise ValueError("Invalid max_overlap")
    select_field, audit_field, legal, supported = generate_fields(rows, rules, request)
    masks = np.zeros((len(candidates), len(rows)), dtype=np.int8)
    for i, (_, _, xi, _, _, _) in enumerate(candidates):
        masks[i, list(xi)] = 1
    c = np.array([item[3] for item in candidates])
    v = np.array([item[4] for item in candidates])

    def score(block, indices):
        # Same roster summation order as the opponent scorer, including exact ties.
        return np.array([block[:, list(candidates[i][2])].sum(axis=1)
                         + block[:, c[i]] + .5 * block[:, v[i]] for i in indices])

    sensitivity = options.get("venue_sensitivity")
    if sensitivity is None:
        weights = np.full(len(selection), 1 / len(selection))
        audit_weights = np.full(len(audit), 1 / len(audit))
    else:
        if not sensitivity.get("source") or len(sensitivity["selection"]) != len(selection) or len(sensitivity["audit"]) != len(audit):
            raise ValueError("Aligned venue context and source required")
        weights = venue_weights(sensitivity["selection"], sensitivity["history"])
        audit_weights = venue_weights(sensitivity["audit"], sensitivity["history"])
    clone = clone_scores(rows,candidates,request,select_field)
    rank = rank_scores(rows,candidates,request,select_field)
    empirical=candidate_scores(rows,candidates,request,select_field)
    transport=transport_cutoff(request,"top_10") if empirical is not None else None
    corrected_limits=thresholds(select_field, selection, size, transport["historical_modeled_equivalent_cutoff"]) if transport is not None else None
    choices = choose(score(selection, range(len(candidates))), masks,
                     *thresholds(select_field, selection, size), size, overlap, weights, c * len(rows) + v,
                     clone=clone, rank=rank, empirical=empirical, corrected_limits=corrected_limits)
    single, multi = thresholds(audit_field, audit, size)
    output = {}
    for goal, indices in choices.items():
        limits = multi if goal == "portfolio" else single
        totals = score(audit, indices)
        flags = events(totals, limits)
        teams = []
        codes = audit_field.codes[:spots-len(indices)]
        for i, points in zip(indices, totals):
            cost, _, xi, cap, vice, _ = candidates[i]
            code = (sum(1 << j for j in xi) << 10) | (cap << 5) | vice
            teams.append({"xi": [rows[j]["id"] for j in xi],
                          "captain": rows[cap]["id"], "vice_captain": rows[vice]["id"],
                          "credits": cost / 100, "mean_points": float(points.mean()),
                          "identical_opponents": int(np.count_nonzero(codes == code)),
                          "empirical_opponent_rank":for_candidate(empirical,i,spots)})
        output[goal] = {"teams": teams, "opponents": spots-len(indices),
                        "weighted_scenario_frequencies": {k: float(v @ audit_weights) for k, v in flags.items()},
                        "audit_counts": {k: int(v.sum()) for k, v in flags.items()},
                        "scenario_frequencies": {k: float(v.mean()) for k, v in flags.items()}}
    return {"status": "SYNTHETIC_FIELD_RESEARCH_ONLY", "rank_probability_calibrated": False,
            "rank_probability": None, "spots": spots, "field_seed": seed,
            "legal_opponent_xis": legal, "supported_opponent_xis": supported,
            "ordered_pairs_screened": pairs, "shortlisted": len(candidates),
            "venue_source": sensitivity["source"] if sensitivity else None,
            "effective_audit_size": float(1 / (audit_weights @ audit_weights)),
            "blocks": {"proposal": len(selection), "selection": len(selection), "audit": len(audit)},
            "ownership_mass_audit": mass, "assumptions": audit_field.ownership_assumptions,
            "share_in_duplicated_lineups":audit_field.duplicate_share,
            "clone_tiebreak":clone_model_version(request) if clone is not None else None,
            "rank_tiebreak":"v3_marginal_7feat_refit_21contests" if rank is not None else None,
            "empirical_rank_objective":"FULL_POPULATION_RANK_CDF" if empirical is not None else None,
            "empirical_rank_transport":transport,
            "objectives": output, "limitations": [
                "Selection and audit each use one synthetic field with replacement.",
                "Scenario frequencies describe model draws only. Empirical rank CDF uses independently held-out historical fixtures, not prospective predictions.",
                "Greedy top-ten coverage over a bounded shortlist. Ties use competition rank."]}
