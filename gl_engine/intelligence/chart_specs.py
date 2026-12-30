"""Declarative AntV-compatible chart specs with transformation provenance.

Synthesizes patterns from:
- MIT `antvis/mcp-server-chart` (sha `301379e5ec69`): structured JSON specs
  for `histogram`, `boxplot`, `scatter`, `dual-axes`, `bar`.
- MIT `microsoft/data-formulator` (sha `5477f0e23642`): explicit derivation
  formula + source-field provenance attached to every chart artifact.
"""
from __future__ import annotations

from typing import Any, Sequence


def _provenance(formula: str, source_fields: list[str], note: str = "") -> dict[str, Any]:
    return {
        "schema": "disha.derivation-provenance.v1",
        "formula": formula,
        "source_fields": source_fields,
        "note": note,
    }


def histogram_spec(
    values: Sequence[float],
    *,
    title: str,
    x_label: str = "value",
    bin_number: int = 12,
    formula: str = "empirical frequency bins",
    source_fields: list[str] | None = None,
) -> dict[str, Any]:
    nums = [float(v) for v in values]
    if not nums:
        raise ValueError("Histogram requires at least one observation.")
    return {
        "chart_type": "histogram",
        "schema_target": "antvis/mcp-server-chart",
        "title": title,
        "binNumber": int(bin_number),
        "axisXTitle": x_label,
        "axisYTitle": "count",
        "data": nums,
        "provenance": _provenance(formula, source_fields or [x_label]),
    }


def boxplot_spec(
    groups: dict[str, Sequence[float]],
    *,
    title: str,
    y_label: str = "fantasy_points",
    formula: str = "per-group empirical distribution (min/Q1/median/Q3/max)",
    source_fields: list[str] | None = None,
) -> dict[str, Any]:
    data = [
        {"category": str(cat), "value": float(v)}
        for cat, vals in groups.items()
        for v in vals
    ]
    if not data:
        raise ValueError("Boxplot requires at least one data point.")
    return {
        "chart_type": "boxplot",
        "schema_target": "antvis/mcp-server-chart",
        "title": title,
        "axisYTitle": y_label,
        "data": data,
        "provenance": _provenance(formula, source_fields or [y_label]),
    }


def scatter_spec(
    points: Sequence[dict[str, Any]],
    *,
    title: str,
    x_key: str,
    y_key: str,
    group_key: str = "group",
    label_key: str = "name",
    formula: str = "x vs y leverage comparison",
) -> dict[str, Any]:
    data = []
    for p in points:
        data.append({
            "x": float(p[x_key]),
            "y": float(p[y_key]),
            "group": str(p.get(group_key, "all")),
            "label": str(p.get(label_key, "")),
        })
    return {
        "chart_type": "scatter",
        "schema_target": "antvis/mcp-server-chart",
        "title": title,
        "axisXTitle": x_key,
        "axisYTitle": y_key,
        "data": data,
        "provenance": _provenance(formula, [x_key, y_key]),
    }


def dual_axes_spec(
    categories: Sequence[str],
    bar_values: Sequence[float],
    line_values: Sequence[float],
    *,
    title: str,
    bar_title: str = "bar",
    line_title: str = "line",
    formula: str = "aligned category bar + line comparison",
    source_fields: list[str] | None = None,
) -> dict[str, Any]:
    if not (len(categories) == len(bar_values) == len(line_values)):
        raise ValueError("dual_axes requires equal-length series.")
    return {
        "chart_type": "dual-axes",
        "schema_target": "antvis/mcp-server-chart",
        "title": title,
        "categories": [str(c) for c in categories],
        "series": [
            {"type": "column", "axisYTitle": bar_title, "data": [float(v) for v in bar_values]},
            {"type": "line", "axisYTitle": line_title, "data": [float(v) for v in line_values]},
        ],
        "provenance": _provenance(formula, source_fields or [bar_title, line_title]),
    }


def bar_spec(
    categories: Sequence[str],
    values: Sequence[float],
    *,
    title: str,
    x_label: str = "metric",
    formula: str = "ranked category values",
    source_fields: list[str] | None = None,
) -> dict[str, Any]:
    if len(categories) != len(values):
        raise ValueError("bar requires equal-length categories and values.")
    return {
        "chart_type": "bar",
        "schema_target": "antvis/mcp-server-chart",
        "title": title,
        "axisXTitle": x_label,
        "data": [{"category": str(c), "value": float(v)} for c, v in zip(categories, values)],
        "provenance": _provenance(formula, source_fields or [x_label]),
    }
