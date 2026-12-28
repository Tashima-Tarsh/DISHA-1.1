"""Chronological, match-blocked validation of caller-supplied rank forecasts.

This is a research candidate, never automatic promotion. A shared regularized
log-odds offset preserves the cumulative ordering of rank cutoffs. Fit uses
only completed, different matches known before the held-out forecast.
"""
from collections import defaultdict
import math
import statistics

BANDS = ("rank_1", "top_5", "top_10", "top_100", "top_003_percent", "top_1_percent")
EPS = 1e-6


def cutoffs(size):
    return dict(zip(BANDS, (1, min(5, size), min(10, size), min(100, size),
                            max(1, math.ceil(size * .0003)), max(1, (size + 99) // 100))))


def validate_cdf(probabilities, size):
    if type(size) is not int or size < 2:
        raise ValueError("Invalid contest size")
    points = [(cutoffs(size)[band], p) for band, p in probabilities.items() if p is not None]
    points.append((size, 1.0))
    points.sort()
    for (_, p) in points:
        if type(p) not in (float, int) or not math.isfinite(p) or not 0 <= p <= 1:
            raise ValueError("Invalid cumulative rank probability")
    for (a, p), (b, q) in zip(points, points[1:]):
        if p > q + 1e-9 or (a == b and abs(p - q) > 1e-9):
            raise ValueError("Rank probabilities contradict field-size cutoffs")


def _adjust(p, offset):
    p = min(1 - EPS, max(EPS, p))
    logit = math.log(p) - math.log1p(-p) + offset
    return 1 / (1 + math.exp(-logit))


def _fit(blocks):
    """MAP intercept with N(0, 2^2) prior; each cricket match has unit weight."""
    # (probability, result) rows are already distinct nontrivial cutoffs.
    if not blocks:
        return 0.0
    # Cache logits and match weights; safeguarded Newton solves the convex
    # one-dimensional objective without a large grid or extra dependencies.
    terms = []
    for block in blocks:
        weight = 1 / len(block)
        for p, y in block:
            p = min(1 - EPS, max(EPS, p))
            terms.append((math.log(p) - math.log1p(-p), y, weight))
    lo, hi = -20.0, 20.0
    offset = 0.0
    for _ in range(30):
        gradient = offset / 4
        curvature = 0.25
        for logit, y, w in terms:
            p = 1 / (1 + math.exp(-logit - offset))
            gradient += w * (p - y)
            curvature += w * p * (1 - p)
        if abs(gradient) < 1e-9:
            break
        if gradient > 0:
            hi = offset
        else:
            lo = offset
        candidate = offset - gradient / curvature
        offset = candidate if lo < candidate < hi else (lo + hi) / 2
    return offset


def _outcome_support(blocks, band):
    # Support must span different matches, not just two contests on one match.
    positives = {match for match, rows in blocks.items()
                 if any(band in row["probabilities"] and row["rank"] <= cutoffs(row["size"])[band]
                        and cutoffs(row["size"])[band] < row["size"] for row in rows)}
    negatives = {match for match, rows in blocks.items()
                 if any(band in row["probabilities"] and row["rank"] > cutoffs(row["size"])[band] for row in rows)}
    return bool(positives and negatives and len(positives | negatives) >= 2)


def _score(rows):
    """Each match contributes equally, irrespective of number of contest records."""
    def loss(p, y):
        return -math.log(max(p if y else 1 - p, 1e-15))
    matches = defaultdict(list)
    for row in rows:
        matches[row["match"]].append(row)
    blocks = []
    for group in matches.values():
        def mean(fn):
            return statistics.mean(fn(r) for r in group)
        blocks.append({
            "raw_brier": mean(lambda r: (r["raw"] - r["actual"]) ** 2),
            "candidate_brier": mean(lambda r: (r["candidate"] - r["actual"]) ** 2),
            "raw_log_loss": mean(lambda r: loss(r["raw"], r["actual"])),
            "candidate_log_loss": mean(lambda r: loss(r["candidate"], r["actual"])),
            "uniform_no_ties_brier": mean(lambda r: (r["uniform"] - r["actual"]) ** 2),
            "raw_mean": mean(lambda r: r["raw"]),
            "candidate_mean": mean(lambda r: r["candidate"]),
            "observed_rate": mean(lambda r: r["actual"]),
        })
    if not blocks:
        return {"status": "INSUFFICIENT_CHRONOLOGICAL_EVIDENCE", "contests": 0, "matches": 0}
    metrics = {k: statistics.mean(b[k] for b in blocks) for k in blocks[0]}
    differences = [b["candidate_brier"] - b["raw_brier"] for b in blocks]
    support = any(r["actual"] for r in rows) and any(not r["actual"] for r in rows)
    return {"status": "OUT_OF_SAMPLE_DIAGNOSTIC" if support and len(blocks) > 1
            else "INSUFFICIENT_OUTCOME_SUPPORT",
            "contests": len(rows), "matches": len(blocks),
            "event_matches": len({r["match"] for r in rows if r["actual"]}),
            "non_event_matches": len({r["match"] for r in rows if not r["actual"]}),
            **metrics,
            "paired_match_brier_delta": statistics.mean(differences),
            "paired_match_brier_delta_se": statistics.stdev(differences) / math.sqrt(len(blocks))
            if len(blocks) > 1 else None}


def evaluate(rows):
    """Evaluate on later matches, separately by platform and field-evidence mode.

    Rows from the same match are never in both train and test. All observations
    from that match must be available before another match's prediction cutoff
    to enter training. Structural certain events are not fitted or evaluated.
    """
    cohorts = defaultdict(lambda: defaultdict(list))
    for row in rows:
        # Legacy forecasts support the original bands only. Newer forecasts are
        # comparable on that intersection; missing newer bands stay unreported.
        required = BANDS if "top_003_percent" in row["probabilities"] else ("rank_1", "top_5", "top_10", "top_1_percent")
        if any(row["probabilities"].get(b) is None for b in required):
            continue
        validate_cdf(row["probabilities"], row["size"])
        cohorts[(row["platform"], row["mode"], len(str(row["size"])) - 1)][row["match"]].append(row)
    reports = []
    for (platform, mode, scale), blocks in sorted(cohorts.items()):
        evaluated = defaultdict(list)
        counts = defaultdict(int)
        for match, held in sorted(blocks.items(), key=lambda item: min(row["forecast_at"] for row in item[1])):
            cutoff = min(row["forecast_at"] for row in held)
            prior = {key: group for key, group in blocks.items() if key != match
                     and max(row["result_at"] for row in group) < cutoff}
            bands = {b for b in BANDS if _outcome_support(prior, b)}
            if not bands:
                counts["no_prior_event_and_non_event"] += 1
                continue
            training = []
            for group in prior.values():
                examples = []
                for row in group:
                    size = row["size"]
                    seen = set()
                    for band, k in cutoffs(size).items():
                        if band not in bands or k >= size or k in seen or band not in row["probabilities"]:
                            continue
                        seen.add(k)
                        examples.append((row["probabilities"][band], int(row["rank"] <= k)))
                if examples:
                    training.append(examples)
            offset = _fit(training)
            # Use one offset for all supported cutoffs, preserving nesting.
            for row in held:
                for band, k in cutoffs(row["size"]).items():
                    if band not in bands or k >= row["size"] or band not in row["probabilities"]:
                        continue
                    p = row["probabilities"][band]
                    evaluated[band].append({"match": match, "raw": p,
                        "candidate": _adjust(p, offset),
                        "actual": int(row["rank"] <= k), "uniform": k / row["size"]})
        reports.append({"platform": platform, "field_evidence_mode": mode,
                        "spot_range": [10**scale, 10**(scale+1)-1],
                        "distinct_matches": len(blocks), "skipped_folds": dict(counts),
                        "rank_bands": {band: _score(evaluated[band]) for band in BANDS}})
    return {"status": "WALK_FORWARD_RESEARCH_DIAGNOSTIC" if reports
            else "NO_COMPLETE_QUALIFYING_RANK_FORECASTS",
            "method": "chronological_match_blocked_regularized_shared_log_odds",
            "source_independently_verified": False, "production_model_modified": False,
            "actual_contest_rank_calibrated": False,
            "complete_forecast_records": sum(len(group) for blocks in cohorts.values() for group in blocks.values()),
            "cohorts": reports}

