"""Descriptive cohort contrast with explicit contrary-evidence reporting.

Clean-room implementation of the cross-examination methodology documented in
`mavaali/cricket-mcp` (`docs/cohort-comparisons.md`; repo license undeclared,
zero source code copied). Reports overlapping observations, small-sample
insufficient-evidence guards, and contrary cases rather than claiming causality.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Callable, Iterable


def compare_cohorts(
    rows: Iterable[dict[str, Any]],
    metric_key: str,
    group_a_pred: Callable[[dict[str, Any]], bool],
    group_b_pred: Callable[[dict[str, Any]], bool],
    *,
    label_a: str = "group_a",
    label_b: str = "group_b",
    stratify_by: str | None = None,
    id_key: str = "match_id",
    min_group_n: int = 2,
    max_contrary_examples: int = 5,
) -> dict[str, Any]:
    """Contrast two explicit cohorts with contrary cases and overlap accounting."""
    data = list(rows)

    def _summarize(subset: list[dict[str, Any]]) -> dict[str, Any]:
        grp_a, grp_b, overlap = [], [], 0
        for row in subset:
            val = row.get(metric_key)
            if val is None:
                continue
            try:
                fval = float(val)
            except (TypeError, ValueError):
                continue
            in_a = bool(group_a_pred(row))
            in_b = bool(group_b_pred(row))
            if in_a:
                grp_a.append((row, fval))
            if in_b:
                grp_b.append((row, fval))
            if in_a and in_b:
                overlap += 1

        n_a, n_b = len(grp_a), len(grp_b)
        mean_a = (sum(v for _, v in grp_a) / n_a) if n_a else None
        mean_b = (sum(v for _, v in grp_b) / n_b) if n_b else None
        if n_a < min_group_n or n_b < min_group_n:
            return {
                "status": "INSUFFICIENT_EVIDENCE",
                "n_a": n_a,
                "n_b": n_b,
                "overlapping_rows": overlap,
                "mean_a": round(mean_a, 4) if mean_a is not None else None,
                "mean_b": round(mean_b, 4) if mean_b is not None else None,
                "delta_a_minus_b": None,
                "contrary_count_a": 0,
                "contrary_count_b": 0,
                "contrary_examples": [],
                "causal_claim": False,
            }
        assert mean_a is not None and mean_b is not None
        delta = mean_a - mean_b
        # Contrary evidence: rows in A on the opposite side of mean_b from delta, and vice versa.
        if delta > 0:
            contrary_a = [(r, v) for r, v in grp_a if v < mean_b]
            contrary_b = [(r, v) for r, v in grp_b if v > mean_a]
        elif delta < 0:
            contrary_a = [(r, v) for r, v in grp_a if v > mean_b]
            contrary_b = [(r, v) for r, v in grp_b if v < mean_a]
        else:
            contrary_a, contrary_b = [], []

        examples = sorted(
            [
                {"group": label_a, "id": str(r.get(id_key, "")), metric_key: v}
                for r, v in contrary_a
            ]
            + [
                {"group": label_b, "id": str(r.get(id_key, "")), metric_key: v}
                for r, v in contrary_b
            ],
            key=lambda x: (x["group"], x["id"]),
        )[:max_contrary_examples]

        return {
            "status": "DESCRIPTIVE_CONTRAST_ONLY",
            "n_a": n_a,
            "n_b": n_b,
            "overlapping_rows": overlap,
            "mean_a": round(mean_a, 4),
            "mean_b": round(mean_b, 4),
            "delta_a_minus_b": round(delta, 4),
            "contrary_count_a": len(contrary_a),
            "contrary_count_b": len(contrary_b),
            "contrary_examples": examples,
            "causal_claim": False,
        }

    result: dict[str, Any] = {
        "schema": "disha.cohort-contrast.v1",
        "metric": metric_key,
        "label_a": label_a,
        "label_b": label_b,
        "overall": _summarize(data),
        "strata": {},
        "limitations": [
            "Descriptive contrast only; no significance test or causal claim.",
            "Dependent deliveries/innings are not independent observations.",
        ],
    }
    if stratify_by:
        buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in data:
            buckets[str(row.get(stratify_by, "UNKNOWN"))].append(row)
        result["strata"] = {k: _summarize(v) for k, v in sorted(buckets.items())}
    return result
