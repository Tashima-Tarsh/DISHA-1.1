"""Exact-size modeled contest fields drawn from the same legal player pool.

No opponent evidence or model-score claims are fabricated.  Each generated
field is one random contest realization, with duplicate entries allowed.
"""
from itertools import combinations, islice
import math
import json
from datetime import date
from pathlib import Path
import numpy as np

from .lineup_research import credit_units, ROLES
from .rank_walk_forward import cutoffs as rank_cutoffs

MAX_SPOTS = 10_000_000


def config(request):
    if not isinstance(request, dict) or set(request) - {"spots", "seed", "allow_missing_ownership", "hero11_match_date"} or not {"spots", "seed"} <= set(request):
        raise ValueError("Generated contest requires spots, seed and optional ownership policy")
    if "allow_missing_ownership" in request and type(request["allow_missing_ownership"]) is not bool:
        raise ValueError("Generated ownership policy must be boolean")
    spots, seed = request["spots"], request["seed"]
    if type(spots) is not int or not 2 <= spots <= MAX_SPOTS:
        raise ValueError("Generated contest spots must be 2-10000000")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Generated contest seed must be an unsigned 32-bit integer")
    if "hero11_match_date" in request:
        day = request["hero11_match_date"]
        if not isinstance(day, str) or date.fromisoformat(day) <= date(2026,12,28):
            raise ValueError("Hero11 fit requires a fixture after 2026-12-28")
    return spots, seed


def _legal_rosters(rows, rules, request):
    """Opponent legality uses platform caps, never our special credit target."""
    eligible = [i for i,p in enumerate(rows) if p["eligible"] is True]
    cr = np.array([credit_units(p["credits"]) for p in rows])
    side = np.array([p["side"] == "A" for p in rows])
    roles = np.array([ROLES.index(p["role"]) for p in rows])
    cap = rules["max_per_side"]
    budget = credit_units(rules["credit_budget"])
    own = np.array([float(p["ownership"] or 0) for p in rows])
    # C%/VC% are modeling inputs only. Missing values use an explicitly neutral
    # synthetic prior, not observed zero ownership or a calibrated C/VC model.
    missing = [{"id": p["id"], "field": field} for p in rows if p["eligible"]
               for field in ("ownership", "captain_ownership", "vice_ownership") if p[field] is None]
    if missing and request.get("allow_missing_ownership") is False:
        raise ValueError("Generated ownership-weighted field needs all three player marginals")
    c = np.array([float(p["captain_ownership"] or 0) if p["captain_ownership"] is not None else 100.0 / len(rows) for p in rows])
    v = np.array([float(p["vice_ownership"] or 0) if p["vice_ownership"] is not None else 100.0 / len(rows) for p in rows])
    if any(p["ownership"] is None for p in rows if p["eligible"]):
        raise ValueError("Observed player selection percentages required for synthetic field generation")
    if not np.isfinite([own,c,v]).all() or np.any(np.array([own,c,v]) < 0) or np.any(np.array([own,c,v]) > 100):
        raise ValueError("Invalid field ownership marginals")
    # Conditional independent Bernoulli selection on exactly 11 legal players.
    # Smoothing at extrema is explicit and not an exact marginal-fitting model.
    probability = np.clip(own / 100, 1e-4, 1-1e-4)
    odds = np.log(probability) - np.log1p(-probability)
    blocks, logweights = [], []
    legal_count = 0
    it = combinations(eligible, 11)
    while True:
        block = list(islice(it, 20000))
        if not block:
            break
        z = np.asarray(block, dtype=np.int16)
        split = side[z].sum(1)
        valid = (cr[z].sum(1) <= budget) & (split >= 11-cap) & (split <= cap)
        for k, role in enumerate(ROLES):
            lo, hi = rules["role_limits"][role]
            count = (roles[z]==k).sum(1)
            valid &= (count >= lo) & (count <= hi)
        z = z[valid]
        legal_count += len(z)
        if not len(z):
            continue
        # At least one ordered C/VC pair with nonzero observed weights.
        cw, vw = c[z], v[z]
        supported = ((cw > 0) & ((vw.sum(1,keepdims=True)-vw)>0)).any(1)
        z = z[supported]
        if len(z):
            blocks.append(z)
            logweights.append(odds[z].sum(1))
    if not blocks:
        raise ValueError("No legal opponent XI with supported distinct C/VC")
    rosters = np.concatenate(blocks)
    lp = np.concatenate(logweights)
    weights = np.exp(lp-lp.max())
    weights /= weights.sum()
    return rosters, weights, c, v, legal_count, missing


def _pick(weights, rng):
    cumul = np.cumsum(weights, axis=1)
    totals = cumul[:,-1]
    if np.any(totals <= 0):
        raise ValueError("No supported captain/vice choice")
    draws = rng.random(len(weights))*totals
    return np.sum(cumul <= draws[:,None],axis=1).clip(0, weights.shape[1]-1)


class GeneratedField:
    def __init__(self, rosters, captain, vice, n):
        self.rosters = rosters
        self.captain = captain
        self.vice = vice
        self.n = n
        self.ownership_assumptions = {"status": "LEGACY_CONSTRUCTOR_METADATA_NOT_RECORDED",
                                      "missing_fields": [], "method": "NOT_DECLARED"}
        # Explicit array dtype prevents NumPy 1.x value-based scalar promotion
        # from shifting int16 roster indices with an int16 result.
        mask = np.bitwise_or.reduce(np.left_shift(np.int64(1),rosters.astype(np.int64,copy=False)),axis=1)
        self.codes = (mask << 10)|(captain.astype(np.int64)<<5)|vice
        self.unique_xis = len(np.unique(mask))
        _, frequencies = np.unique(self.codes, return_counts=True)
        self.unique_entries = len(frequencies)
        self.duplicate_share = float(frequencies[frequencies>1].sum()/len(self.codes))

    def sorted_scores(self, samples, *, scenario_chunk=32, field_chunk=4096):
        x = np.asarray(samples,float)
        if x.ndim != 2 or x.shape[1] != self.n or not len(x) or not np.isfinite(x).all():
            raise ValueError("Finite joint player samples required")
        if type(scenario_chunk) is not int or scenario_chunk < 1 or type(field_chunk) is not int or field_chunk < 1:
            raise ValueError("Positive scenario and field chunk sizes required")
        scores = np.empty((len(x),len(self.rosters)),float)
        for start in range(0, len(x), scenario_chunk):
            end = min(start + scenario_chunk, len(x))
            block = x[start:end]
            for j in range(0,len(self.rosters),field_chunk):
                stop=min(j+field_chunk,len(self.rosters))
                roster=self.rosters[j:stop]
                scores[start:end,j:stop]=block[:,roster].sum(2)+block[:,self.captain[j:stop]]+.5*block[:,self.vice[j:stop]]
        scores.sort(axis=1)
        return scores

    def shortlist_ranks(self, samples, scores):
        """Sort each scenario once. Keep only the candidate ranks and ties."""
        scores = np.asarray(scores, float)
        if (scores.ndim != 2 or scores.shape[1] != len(samples)
                or not np.isfinite(scores).all()):
            raise ValueError("Aligned finite shortlist scores required")
        ranks = np.empty(scores.shape, dtype=np.int64)
        unique = np.empty(scores.shape, dtype=bool)
        for i in range(len(samples)):
            row = self.sorted_scores(samples[i:i+1])[0]
            ranks[:, i] = 1 + len(row) - np.searchsorted(row, scores[:, i], side="right")
            unique[:, i] = scores[:, i] > row[-1]
        return ranks, unique

    def evaluate_scores(self, samples, chosen_scores, *, scenario_chunk=32, field_chunk=4096):
        x = np.asarray(samples, float)
        if x.ndim != 2 or x.shape[1] != self.n or not len(x) or not np.isfinite(x).all():
            raise ValueError("Finite joint player samples required")
        chosen = np.asarray(chosen_scores, float)
        if chosen.shape != (len(x),) or not np.isfinite(chosen).all():
            raise ValueError("Aligned target scores required")
        higher = np.zeros(len(x), dtype=np.int64)
        equal = np.zeros(len(x), dtype=np.int64)
        for start in range(0, len(x), scenario_chunk):
            end = min(start + scenario_chunk, len(x))
            block = x[start:end]
            target = chosen[start:end]
            for j in range(0, len(self.rosters), field_chunk):
                stop = min(j + field_chunk, len(self.rosters))
                roster = self.rosters[j:stop]
                scores = block[:, roster].sum(2) + block[:, self.captain[j:stop]] + .5 * block[:, self.vice[j:stop]]
                differences = scores - target[:, None]
                higher[start:end] += (differences > 0).sum(axis=1)
                equal[start:end] += (differences == 0).sum(axis=1)
        total = len(self.rosters) + 1
        cutoffs = rank_cutoffs(total)
        counts = {name: int((1 + higher <= cutoff).sum()) for name, cutoff in cutoffs.items()}
        return {"scenarios": len(x), "sole_first": int(((higher == 0) & (equal == 0)).sum()),
                "first_including_ties": int((higher == 0).sum()), "tied_first": int(((higher == 0) & (equal > 0)).sum()),
                **counts, **{name + "_mcse": math.sqrt((count / len(x)) * (1 - count / len(x)) / len(x))
                             for name, count in counts.items()}, "expected_rank": float((1 + higher).mean()),
                "evaluation_memory": "BOUNDED_SCENARIO_AND_FIELD_CHUNKS"}

    def duplicate_count(self, xi, c, v):
        mask = sum(1<<int(i) for i in xi)
        return int(np.count_nonzero(self.codes == ((mask<<10)|(int(c)<<5)|int(v))))

    def summary(self, rows):
        total = len(self.rosters)
        marginals = {}
        for key, observed, counts in (
            ("ownership","ownership",np.bincount(self.rosters.ravel(),minlength=self.n)),
            ("captain_ownership","captain_ownership",np.bincount(self.captain,minlength=self.n)),
            ("vice_ownership","vice_ownership",np.bincount(self.vice,minlength=self.n)),
        ):
            actual = counts/total*100
            source=np.array([float(p[observed]) if p[observed] is not None else np.nan for p in rows])
            marginals[key]={"mean_absolute_percentage_point_error":float(np.nanmean(np.abs(actual-source))) if np.isfinite(source).any() else None,
                            "realized_pct":{p["id"]:float(actual[i]) for i,p in enumerate(rows)}}
        return {"generated_opponent_entries":total,"unique_opponent_xis":self.unique_xis,
                "unique_opponent_entries_with_cvc":self.unique_entries,
                "share_in_duplicated_lineups":self.duplicate_share,
                "duplicate_opponent_entries":total-self.unique_entries,
                "marginal_fit_diagnostics":marginals,
                "ownership_assumptions":self.ownership_assumptions,
                "rank_probability_calibrated":False}


def clone_scores(rows, candidates, request):
    """Hero11 duplicate-lineup tie-break only. Never estimate missing C/VC shares."""
    if ("hero11_match_date" not in request or not 116511 <= request["spots"] <= 592912
            or any(p[key] is None for p in rows if p["eligible"]
                   for key in ("ownership", "captain_ownership", "vice_ownership"))):
        return None
    fit = json.loads(Path(__file__).with_name("hero11_field.json").read_text())["clone_model"]["classifier"]
    features = []
    for _, _, xi, c, v, _ in candidates:
        sel = np.array([float(rows[j]["ownership"]) / 100 for j in xi])
        features.append([math.log(max(.0005, float(rows[c]["captain_ownership"]) / 100)),
                         math.log(max(.0005, float(rows[v]["vice_ownership"]) / 100)),
                         sel.mean(), (sel < .20).sum(), (sel < .10).sum(), (sel >= .70).sum(),
                         math.log10(request["spots"])])
    standardized = (np.array(features) - fit["scaler_mean"]) / fit["scaler_std"]
    return 1 / (1 + np.exp(-(standardized @ fit["coef"] + fit["intercept"])))


def generate_fields(rows, rules, request):
    """Return separate selection and audit contest realizations, N-1 each."""
    spots, seed = config(request)
    if rules.get("captain_multiplier",2)!=2 or rules.get("vice_multiplier",1.5)!=1.5:
        raise ValueError("Generated contest requires Dream11 2x/1.5x scoring")
    learned = "hero11_match_date" in request
    missing_sel = [{"id":p["id"],"field":"ownership"} for p in rows if p["eligible"] and p["ownership"] is None]
    if learned:
        from .hero11_predictions import estimate as forecast, calibrate, balance_pairs
        predictions = forecast(rows)
        if missing_sel and request.get("allow_missing_ownership") is True:
            rows = [dict(p,ownership=predictions[p["id"]]["ownership"])
                    if p["eligible"] and p["ownership"] is None else p for p in rows]
    z, weights, c, v, legal_count, missing = _legal_rosters(rows, rules, request)
    missing += missing_sel
    if learned:
        weights, calibration = calibrate(z, weights, rows, seed)
        fit = json.loads(Path(__file__).with_name("hero11_field.json").read_text())
        share = np.array([float(p["ownership"] or 0)/100 for p in rows])
        bands = np.minimum(9, (share*10).astype(int))
        c_missing = np.array([p["captain_ownership"] is None for p in rows])
        v_missing = np.array([p["vice_ownership"] is None for p in rows])
        # Observed C/VC percentages are unconditional. Convert to within-XI weights.
        c = np.where(c_missing, np.array(fit["captain"])[bands], c/np.maximum(100*share,.01))
        v = np.where(v_missing, 1., v/np.maximum(100*share,.01))
        conditional = np.array(fit["vice"])
        targets = [np.array([predictions[p["id"]][key]/100 if p["eligible"] else 0. for p in rows])
                   for key in ("captain_ownership","vice_ownership")]
        if all(abs(t.sum()-1) < .1 for t in targets):
            targets = [t/t.sum() for t in targets]
            pilot = np.random.default_rng([seed,1702]).choice(len(z),8192,p=weights)
            c, v, diagnostics = balance_pairs(z[pilot],c,v,*targets,conditional,v_missing,bands)
            calibration.update(diagnostics)
    fields=[]
    for stream in np.random.SeedSequence(seed).spawn(2):
        rng=np.random.default_rng(stream)
        selected=z[rng.choice(len(z),size=spots-1,replace=True,p=weights)]
        # C and VC are ordered; exclude the chosen captain from VC.
        cw=c[selected]
        vw=v[selected]
        cw=np.where((vw.sum(1,keepdims=True)-vw)>0,cw,0)
        ci=_pick(cw,rng)
        if learned and v_missing.any():
            captain_band = bands[selected[np.arange(len(selected)),ci]]
            vw = np.where(v_missing[selected], vw * conditional[captain_band[:,None], bands[selected]], vw)
        vw[np.arange(len(selected)),ci]=0
        vi=_pick(vw,rng)
        captain=selected[np.arange(len(selected)),ci]
        vice=selected[np.arange(len(selected)),vi]
        field = GeneratedField(selected,captain,vice,len(rows))
        field.ownership_assumptions = {"status": "UNKNOWN_OWNERSHIP_ASSUMPTIONS" if missing else "COMPLETE_MARGINALS_SUPPLIED",
                                       "missing_fields": missing, "method": "NEUTRAL_SYNTHETIC_PRIOR_NOT_OBSERVED_ZERO" if missing else "SUPPLIED_MARGINAL_WEIGHTS"}
        if learned:
            model = fit["duplication"]
            c_share = np.bincount(captain,minlength=len(rows))/len(captain)
            features = [math.log10(spots),c_share.max(),np.sort(share)[-3:].mean(),c_share@c_share]
            estimate = float(np.clip(model["bias"] + np.dot(features,model["coef"]),0,1))
            field.ownership_assumptions.update(
                method="HERO11_CONDITIONAL_CHOICE", ownership_predictions=predictions,
                marginal_fit=calibration, training_matches=fit["matches"],
                training_through=fit["through"], duplicate_share_estimate=estimate,
                duplicate_estimate_scope="Ridge diagnostic using simulated captain shares",
                duplicate_estimate_extrapolated=not 116511 <= spots <= 592912)
        fields.append(field)
    return fields[0],fields[1],legal_count,len(z)


def evaluate(sorted_field_scores, scores):
    """Exact competition rank with bounded scenario memory and exact ties."""
    scores=np.asarray(scores,float)
    if scores.ndim != 1 or not len(scores) or len(sorted_field_scores) != len(scores) or not np.isfinite(scores).all():
        raise ValueError("Nonempty aligned finite scenario scores required")
    size = len(sorted_field_scores[0])
    for row in sorted_field_scores:
        row = np.asarray(row, float)
        if row.ndim != 1 or size < 1 or len(row) != size or not np.isfinite(row).all() or np.any(row[1:] < row[:-1]):
            raise ValueError("Complete equally sized sorted finite opponent fields required")
    # Fantasy totals are deterministic linear scores. Compare the stored values,
    # not score +/- an epsilon which may round onto or beyond a large score.
    bounds=[(np.searchsorted(row,score,side="left"),np.searchsorted(row,score,side="right"))
            for row,score in zip(sorted_field_scores,scores)]
    higher=np.array([len(row)-hi for row,(lo,hi) in zip(sorted_field_scores,bounds)])
    equal=np.array([hi-lo for lo,hi in bounds])
    rank=1+higher
    total = len(sorted_field_scores[0]) + 1 if len(sorted_field_scores) else 0
    cutoffs = rank_cutoffs(total)
    counts = {name: int((rank <= cutoff).sum()) for name, cutoff in cutoffs.items()}
    return {"scenarios":len(scores),"sole_first":int(((higher==0)&(equal==0)).sum()),
            "first_including_ties":int((higher==0).sum()),"tied_first":int(((higher==0)&(equal>0)).sum()),
            **counts, **{name + "_mcse": math.sqrt((count / len(scores)) * (1 - count / len(scores)) / len(scores))
                         for name, count in counts.items()}, "expected_rank":float(rank.mean())}


def report(field, score_distribution, chosen_scores, xi, c, v, rows, config, legal_count, supported_count,
           *, player_samples=None):
    # Pre-scored opponent totals must never be indexed as player observations.
    if (score_distribution is None) == (player_samples is None):
        raise ValueError("Supply either sorted opponent scores or player samples")
    if player_samples is None:
        if np.shape(score_distribution) != (len(chosen_scores), len(field.rosters)):
            raise ValueError("Opponent distribution must match the field")
        rank = evaluate(score_distribution, chosen_scores)
    else:
        rank = field.evaluate_scores(player_samples, chosen_scores)
    n=rank["scenarios"]
    learned = field.ownership_assumptions.get("method") == "HERO11_CONDITIONAL_CHOICE"
    policy = ("Historical Hero11 conditional C/VC weights for missing observations" if learned
              else "Neutral synthetic C/VC prior when unavailable; never observed zero ownership")
    return {"status":"MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED",
            "model":"HERO11_CONDITIONAL_CHOICE" if learned else "LEGAL_XI_CONDITIONAL_INDEPENDENT_OWNERSHIP_ODDS_AND_ORDERED_CVC",
            "contest_spots":config["spots"],"seed":config["seed"],
            "eligible_roster_count_before_cvc_support":legal_count,
            "roster_count_with_positive_cvc_support":supported_count,
            **field.summary(rows),"copies_of_our_exact_xi_and_cvc":field.duplicate_count(xi,c,v),
            **rank,"sole_rank_one_frequency":rank["sole_first"]/n,
            "rank_one_including_ties_frequency":rank["first_including_ties"]/n,
            "tied_rank_one_frequency":rank["tied_first"]/n,
            "top_5_frequency":rank["top_5"]/n,
            "top_10_frequency":rank["top_10"]/n,
            "top_100_frequency":rank["top_100"]/n,
            "top_003_percent_frequency":rank["top_003_percent"]/n,
            "top_1_percent_frequency":rank["top_1_percent"]/n,
            "scenario_partition":"AUDIT_ONLY","selection_and_audit_fields_independent":True,
            "evaluation_memory":rank.get("evaluation_memory", "DENSE_SORTED_FIELD_COMPATIBILITY"),
            "rank_probability_calibrated":False,"guaranteed_rank_one":False,
            "evidence_class":"SYNTHETIC_NOT_OBSERVED_CONTEST_EVIDENCE",
            "cvc_missing_data_policy":policy,
            "limitations":["Model-generated opponent entries, not actual contest exports",
                            "Selection marginal odds smoothed at 0/100%; not fitted joint ownership distribution",
                            policy,
                            "Ordered C/VC weights are conditioned on roster; generated marginals may differ",
                            "Finite saved joint match scenarios; no claim of calibrated future rank probability"]}
