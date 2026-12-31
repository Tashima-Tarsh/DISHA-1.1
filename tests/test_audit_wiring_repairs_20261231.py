"""Regression tests for 2026-12-31 BMAD/Principal Engineering audit repairs (F-001..F-005)."""
from __future__ import annotations

import importlib.util
import pathlib
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _load_edge_db():
    # Load dream11-edge/edge/db.py directly without requiring optional duckdb install
    edge_pkg = types.ModuleType("edge")
    edge_pkg.__path__ = [str(ROOT / "dream11-edge" / "edge")]
    sys.modules.setdefault("edge", edge_pkg)
    cfg = types.ModuleType("edge.config")
    cfg.settings = lambda: None
    sys.modules["edge.config"] = cfg
    dk = types.ModuleType("duckdb")
    sys.modules["duckdb"] = dk
    spec = importlib.util.spec_from_file_location("edge.db", ROOT / "dream11-edge" / "edge" / "db.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_f005_duckdb_upsert_rejects_invalid_sql_identifiers():
    mod = _load_edge_db()
    assert mod._safe_ident("match_stats_1") == '"match_stats_1"'
    for bad in ["players; DROP TABLE users;--", "bad-name", "1leading", "a b", ""]:
        with pytest.raises(ValueError):
            mod._safe_ident(bad)

    class _FakeDF:
        columns = ["ok_col", "bad;col"]
        def __len__(self): return 1

    class _FakeCon:
        def __init__(self): self.calls = []
        def register(self, *a): self.calls.append(("reg", a[0]))
        def execute(self, sql): self.calls.append(("exec", sql))
        def unregister(self, name): self.calls.append(("unreg", name))

    con = _FakeCon()
    with pytest.raises(ValueError):
        mod.upsert(con, "valid_table", _FakeDF())
    assert con.calls == []


def test_f001_f002_fusion_source_guards_against_default_india_and_silent_pass():
    txt = (ROOT / "gl_engine" / "routes" / "fusion.py").read_text(encoding="utf-8")
    assert 'payload.get("toss_winner", "India")' not in txt
    assert "Explicit toss_winner is required" in txt
    assert 'toss_decision not in {"bat", "bowl", "field"}' in txt
    assert '"status": "degraded" if read_errors else "success"' in txt
    assert "read_errors[" in txt


def test_f003_data_hub_surfaces_duckdb_error_type():
    txt = (ROOT / "gl_engine" / "providers" / "data_hub.py").read_text(encoding="utf-8")
    assert 'local.update(status="ERROR", error_type=type(exc).__name__)' in txt


def test_f004_optimization_max_overs_logs_unexpected_errors():
    txt = (ROOT / "gl_engine" / "routes" / "optimization.py").read_text(encoding="utf-8")
    assert "except _web_app.UnknownMatchError:" in txt
    assert "max_overs lookup failed for %s: %s" in txt
