"""Unified zero-dependency ResearchStateGraph & Cricsheet search engine.

Integrates architecture patterns from:
- MIT `langchain-ai/langgraph` (`8f0eb9294b76`): typed state nodes, conditional edges, checkpoints.
- MIT `langchain-ai/deepagents` (`a0d4e8c9654b`): explicit plan checklist & artifact handoffs.
- MIT `ruc-datalab/DeepAnalyze` (`afc697a11675`): bounded tool-verified reasoning loop (NO exec()).
- BSD-3-Clause `datalayer/jupyter-mcp-server` (`a04c1dd91fa1`): cell receipt digests.
- Apache-2.0 `mlflow/mlflow` (`73773bf17381`): params/metrics/tags/artifact run manifest.
- MIT `pipeworx-io/mcp-cricsheet` (`ee1634d2a1cc`): paginated find_matches & chase_search tools.
"""
from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from .chart_specs import bar_spec, dual_axes_spec, histogram_spec
from .cohort_contrast import compare_cohorts
from .elo_par import (
    benchmark_elo_par_chronological,
    build_elo_ratings,
    build_par_table,
    elo_diff_feature,
    ground_key,
    par_for,
)
from .order_sequence import player_order_profiles
from .pressure_metrics import aggregate_player_pressure


def _sha256_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def find_matches(
    matches: Iterable[dict[str, Any]],
    *,
    team: str | None = None,
    venue: str | None = None,
    season: str | None = None,
    before: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Search Cricsheet matches with pagination (inspired by `pipeworx-io/mcp-cricsheet`)."""
    t_low = team.strip().lower() if team else None
    v_low = ground_key(venue) if venue else None
    s_str = str(season).strip() if season is not None else None
    hits = []
    for m in matches:
        info = m.get("info") or {}
        dt = max(str(d) for d in (info.get("dates") or [""]))
        if before is not None and dt >= before:
            continue
        teams = [str(x) for x in (info.get("teams") or [])]
        if t_low and not any(t_low in x.lower() for x in teams):
            continue
        if v_low and v_low not in ground_key(info.get("venue")):
            continue
        if s_str and str(info.get("season", "")) != s_str:
            continue
        hits.append({
            "date": dt,
            "teams": teams,
            "venue": info.get("venue"),
            "season": str(info.get("season", "")),
            "winner": (info.get("outcome") or {}).get("winner"),
            "match_type": info.get("match_type"),
        })
    hits.sort(key=lambda x: x["date"], reverse=True)
    lim = max(1, min(200, int(limit)))
    off = max(0, int(offset))
    return {"total": len(hits), "limit": lim, "offset": off, "matches": hits[off : off + lim]}


def chase_search(
    matches: Iterable[dict[str, Any]],
    *,
    second_innings_result: str = "any",
    min_wickets_remaining: int = 0,
    min_balls_remaining: int = 0,
    venue: str | None = None,
    before: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    """Compound second-innings chase search (inspired by `pipeworx-io/mcp-cricsheet`)."""
    v_low = ground_key(venue) if venue else None
    hits = []
    for m in matches:
        info = m.get("info") or {}
        inns = m.get("innings") or []
        if len(inns) < 2 or info.get("overs") in (None, 0):
            continue
        if info.get("match_type") in ("Test", "MDM"):
            continue
        dt = max(str(d) for d in (info.get("dates") or [""]))
        if before is not None and dt >= before:
            continue
        if v_low and v_low not in ground_key(info.get("venue")):
            continue
        # Exclude DLS-revised chases where target != inn1+1 or outcome method is set.
        if (info.get("outcome") or {}).get("method"):
            continue
        r1 = sum(int((d.get("runs") or {}).get("total", 0)) for o in inns[0].get("overs") or [] for d in o.get("deliveries") or [])
        target = r1 + 1
        r2, w2, b2 = 0, 0, 0
        for o in inns[1].get("overs") or []:
            for d in o.get("deliveries") or []:
                r2 += int((d.get("runs") or {}).get("total", 0))
                ex = d.get("extras") or {}
                if "wides" not in ex and "noballs" not in ex:
                    b2 += 1
                w2 += len(d.get("wickets") or [])
        total_balls = int(info["overs"]) * int(info.get("balls_per_over", 6))
        won = r2 >= target
        if second_innings_result == "won" and not won:
            continue
        if second_innings_result == "lost" and won:
            continue
        wkts_rem = max(0, 10 - w2)
        balls_rem = max(0, total_balls - b2)
        if wkts_rem < min_wickets_remaining or balls_rem < min_balls_remaining:
            continue
        hits.append({
            "date": dt,
            "venue": info.get("venue"),
            "chasing_team": inns[1].get("team"),
            "target": target,
            "chase_score": r2,
            "won": won,
            "wickets_remaining": wkts_rem,
            "balls_remaining": balls_rem,
        })
    hits.sort(key=lambda x: x["date"], reverse=True)
    lim = max(1, min(200, int(limit)))
    off = max(0, int(offset))
    return {"total": len(hits), "limit": lim, "offset": off, "chases": hits[off : off + lim]}


@dataclass
class CellReceipt:
    node: str
    status: str
    elapsed_ms: float
    inputs_sha256: str
    outputs_sha256: str
    summary: dict[str, Any] = field(default_factory=dict)


class ResearchStateGraph:
    """Zero-dependency stateful DAG with plan tracking, checkpoints, and MLflow export."""

    def __init__(self, name: str, *, max_steps: int = 16):
        self.name = name
        self.max_steps = max_steps
        self._nodes: dict[str, Callable[[dict[str, Any]], dict[str, Any]]] = {}
        self._edges: dict[str, Callable[[dict[str, Any]], str | None]] = {}
        self._entry: str | None = None

    def add_node(self, node_name: str, fn: Callable[[dict[str, Any]], dict[str, Any]]) -> "ResearchStateGraph":
        self._nodes[node_name] = fn
        if self._entry is None:
            self._entry = node_name
        return self

    def set_entry(self, node_name: str) -> "ResearchStateGraph":
        if node_name not in self._nodes:
            raise KeyError(node_name)
        self._entry = node_name
        return self

    def add_edge(self, src: str, dst: str | None) -> "ResearchStateGraph":
        self._edges[src] = lambda _state, _d=dst: _d
        return self

    def add_conditional_edge(self, src: str, router: Callable[[dict[str, Any]], str | None]) -> "ResearchStateGraph":
        self._edges[src] = router
        return self

    def run(self, initial_state: dict[str, Any]) -> dict[str, Any]:
        if self._entry is None:
            raise RuntimeError("Graph has no entry node.")
        state = dict(initial_state)
        plan = list(self._nodes.keys())
        receipts: list[dict[str, Any]] = []
        current: str | None = self._entry
        steps = 0
        while current is not None and steps < self.max_steps:
            fn = self._nodes[current]
            in_sha = _sha256_json({"node": current, "keys": sorted(state.keys())})
            t0 = time.perf_counter()
            update = fn(state) or {}
            elapsed = round((time.perf_counter() - t0) * 1000.0, 2)
            state.update(update)
            out_sha = _sha256_json(update)
            rc = CellReceipt(
                node=current,
                status="OK",
                elapsed_ms=elapsed,
                inputs_sha256=in_sha,
                outputs_sha256=out_sha,
                summary={"updated_keys": sorted(update.keys())},
            )
            receipts.append(rc.__dict__)
            steps += 1
            router = self._edges.get(current)
            current = router(state) if router else None
        return {
            "graph": self.name,
            "plan": plan,
            "steps_executed": steps,
            "terminated_cleanly": current is None,
            "receipts": receipts,
            "state": state,
        }


def to_mlflow_run_payload(
    *,
    experiment_name: str,
    run_name: str,
    params: dict[str, Any],
    metrics: dict[str, float | int | None],
    tags: dict[str, str],
    artifacts: dict[str, Any],
) -> dict[str, Any]:
    """Build an MLflow-compatible tracking payload without requiring a running MLflow server."""
    clean_metrics = {k: float(v) for k, v in metrics.items() if v is not None}
    return {
        "schema": "disha.mlflow-run.v1",
        "experiment_name": experiment_name,
        "run_name": run_name,
        "params": params,
        "metrics": clean_metrics,
        "tags": tags,
        "artifact_sha256": _sha256_json(artifacts),
    }


def run_cricket_research_pipeline(
    matches: list[dict[str, Any]],
    *,
    before: str,
    team_a: str,
    team_b: str,
    venue: str,
    league: str = "bbl",
    pool: str = "20",
) -> dict[str, Any]:
    """Execute the full interconnected 6-node upstream research pipeline on real match data."""
    g = ResearchStateGraph("disha_upstream_cricket_research_v1", max_steps=10)

    def node_elo_par(st: dict[str, Any]) -> dict[str, Any]:
        ms = st["matches"]
        ratings = build_elo_ratings(ms, before=before)
        pt = build_par_table(ms, before=before)
        bench = benchmark_elo_par_chronological(ms, warmup_matches=min(25, max(1, len(ms) // 4)))
        ra, ga = ratings.get(pool, {}).get(team_a.lower(), (1500.0, 0))
        rb, gb = ratings.get(pool, {}).get(team_b.lower(), (1500.0, 0))
        return {
            "elo_summary": {
                "team_a": team_a, "elo_a": round(ra, 1), "games_a": ga,
                "team_b": team_b, "elo_b": round(rb, 1), "games_b": gb,
                "elo_diff_feature": round(elo_diff_feature(ra, ga, rb, gb), 4),
            },
            "venue_par": round(par_for(pt, venue, league), 1),
            "unique_grounds": pt["unique_grounds"],
            "elo_par_benchmark": bench,
        }

    def node_orders(st: dict[str, Any]) -> dict[str, Any]:
        profs = player_order_profiles(st["matches"], before=before)
        return {"order_profiles_count": len(profs), "order_profiles": profs}

    def node_pressure(st: dict[str, Any]) -> dict[str, Any]:
        pres = aggregate_player_pressure(st["matches"], before=before)
        return {"pressure_profiles_count": len(pres), "pressure_profiles": pres}

    def node_contrast(st: dict[str, Any]) -> dict[str, Any]:
        rows = []
        vkey = ground_key(venue)
        for m in st["matches"]:
            info = m.get("info") or {}
            dt = max(str(d) for d in (info.get("dates") or [""]))
            if dt >= before or not m.get("innings"):
                continue
            r1 = sum(int((d.get("runs") or {}).get("total", 0)) for o in m["innings"][0].get("overs") or [] for d in o.get("deliveries") or [])
            rows.append({
                "match_id": f"{dt}_{'-'.join(info.get('teams') or [])}",
                "venue_key": ground_key(info.get("venue")),
                "first_inns_runs": r1,
                "season": str(info.get("season", "")),
            })
        contrast = compare_cohorts(
            rows, "first_inns_runs",
            lambda r: r["venue_key"] == vkey,
            lambda r: r["venue_key"] != vkey,
            label_a=venue, label_b="other_grounds", stratify_by="season",
        )
        return {"venue_contrast": contrast, "first_inns_series": [r["first_inns_runs"] for r in rows]}

    def node_charts(st: dict[str, Any]) -> dict[str, Any]:
        hist = histogram_spec(
            st["first_inns_series"],
            title=f"{league.upper()} 1st Innings Distribution (before {before})",
            x_label="first_inns_runs",
            formula="sum(delivery.runs.total) per 1st innings",
        )
        elo_bar = bar_spec(
            [team_a, team_b],
            [st["elo_summary"]["elo_a"], st["elo_summary"]["elo_b"]],
            title=f"Chronological Elo: {team_a} vs {team_b}",
            x_label="elo_rating",
            formula="K=24 chronological Elo, base=1500",
        )
        par_vs = dual_axes_spec(
            [venue, "Other Grounds"],
            [st["venue_contrast"]["overall"]["mean_a"] or 0.0, st["venue_contrast"]["overall"]["mean_b"] or 0.0],
            [st["venue_par"], st["venue_par"]],
            title="Venue Observed vs Shrunk Par",
            bar_title="observed_1st_inns_mean",
            line_title="shrunk_par",
        )
        return {"chart_specs": {"first_inns_histogram": hist, "elo_bar": elo_bar, "par_comparison": par_vs}}

    def node_mlflow(st: dict[str, Any]) -> dict[str, Any]:
        b = st["elo_par_benchmark"]
        ml = to_mlflow_run_payload(
            experiment_name="disha-upstream-16-benchmark",
            run_name=f"{league}_elo_par_order_pressure_{before}",
            params={"before": before, "league": league, "pool": pool, "elo_k": 24.0, "par_shrink_k": 15.0},
            metrics={
                "elo_log_loss": b["elo_log_loss"],
                "baseline_coin_log_loss": b["baseline_coin_log_loss"],
                "elo_brier": b["elo_brier"],
                "shrunk_par_mae": b["shrunk_par_mae"],
                "constant_par_mae": b["constant_par_mae"],
                "order_profiles_count": st["order_profiles_count"],
                "pressure_profiles_count": st["pressure_profiles_count"],
                "unique_grounds": st["unique_grounds"],
            },
            tags={"scope": "HISTORICAL_BENCHMARK_ONLY", "license_clean": "true", "prospective_calibrated": "false"},
            artifacts={"elo_summary": st["elo_summary"], "venue_par": st["venue_par"]},
        )
        return {"mlflow_run": ml}

    (
        g.add_node("elo_par", node_elo_par)
        .add_node("order_sequence", node_orders)
        .add_node("pressure_metrics", node_pressure)
        .add_node("cohort_contrast", node_contrast)
        .add_node("chart_specs", node_charts)
        .add_node("mlflow_receipt", node_mlflow)
        .add_edge("elo_par", "order_sequence")
        .add_edge("order_sequence", "pressure_metrics")
        .add_edge("pressure_metrics", "cohort_contrast")
        .add_edge("cohort_contrast", "chart_specs")
        .add_edge("chart_specs", "mlflow_receipt")
        .add_edge("mlflow_receipt", None)
    )
    out = g.run({"matches": matches})
    # Drop raw heavyweight match array from returned summary
    st = out["state"]
    st.pop("matches", None)
    st.pop("order_profiles", None)
    st.pop("pressure_profiles", None)
    st.pop("first_inns_series", None)
    return out
