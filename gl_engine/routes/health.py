"""Health, provider readiness, model validation, and retired compatibility routes."""
from __future__ import annotations

import importlib.util
import platform
import time
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException

from ..db_paths import resolve_t20_db_path

router = APIRouter(tags=["health"])


@router.get("/api/health")
def get_health():
    """Process liveness plus measured database readiness; no external health claims."""
    import duckdb
    from ..wt20_analytics import DB_PATH

    database = {
        "engine": "DuckDB",
        "status": "not_found",
        "deliveries_indexed": None,
        "matches_indexed": None,
        "latency_ms": None,
    }
    started = time.perf_counter()
    if DB_PATH.exists():
        try:
            with duckdb.connect(str(DB_PATH), read_only=True) as con:
                database["deliveries_indexed"] = con.execute("SELECT count(*) FROM deliveries").fetchone()[0]
                database["matches_indexed"] = con.execute("SELECT count(*) FROM matches").fetchone()[0]
            database.update(status="connected", latency_ms=round((time.perf_counter() - started) * 1000, 2))
        except Exception:
            database["status"] = "unavailable"
    solver_available = importlib.util.find_spec("ortools") is not None
    return {
        "status": "healthy" if database["status"] == "connected" and solver_available else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "database": database,
        "python_version": platform.python_version(),
        "models": {
            "optimizer": "installed" if solver_available else "unavailable",
            "validation": "[VERIFY REQUIRED]",
            "providers": "not_probed",
        },
    }


@router.get("/api/data-sources/status")
def get_data_sources_status():
    """Report measured local archive and on-demand provider connectivity."""
    from ..providers.cricbuzz import CricbuzzClient
    from ..providers.data_hub import CricketDataHub
    from ..providers.espn import ESPNCricinfoClient
    from ..universal_engine import DB_PATH

    observed = datetime.now(timezone.utc).isoformat()
    hub = CricketDataHub(DB_PATH)
    archive = hub.get_provider_telemetry()
    sources = []
    for client in (ESPNCricinfoClient(), CricbuzzClient()):
        started = time.monotonic()
        try:
            _matches, health = client.discover()
            health["latency_ms"] = round((time.monotonic() - started) * 1000, 1)
            sources.append(health)
        except Exception as exc:
            sources.append({
                "provider": client.provider,
                "status": "UNAVAILABLE",
                "error_type": type(exc).__name__,
                "error": str(exc)[:300],
                "latency_ms": round((time.monotonic() - started) * 1000, 1),
            })
    return {
        "status": "MEASURED",
        "timestamp": observed,
        "sources": sources,
        "historical_archive": archive,
    }


@router.get("/api/model/validation")
def get_model_validation_endpoint():
    """Reports out-of-time chronological validation metrics across historical WT20 matches."""
    from ..bayesian_model import get_bayesian_model

    bm = get_bayesian_model()
    return bm.get_model_validation_report()


@router.get("/api/providers/status")
def get_providers_status():
    from ..providers import UnifiedCricketDataHub

    hub = UnifiedCricketDataHub()
    return hub.get_providers_status()


@router.get("/api/cricsheet/duckdb-stats")
def get_duckdb_stats():
    """Returns real-time status and row count from the DuckDB columnar ball-by-ball repository."""
    import duckdb

    db_path = resolve_t20_db_path()
    if not db_path.exists():
        return {"status": "not_initialized", "matches": 0, "deliveries": 0}
    try:
        con = duckdb.connect(str(db_path), read_only=True)
        m_count = con.execute("SELECT count(*) FROM matches").fetchone()[0]
        d_count = con.execute("SELECT count(*) FROM deliveries").fetchone()[0]
        con.close()
        return {"status": "ready", "database": "DuckDB Columnar", "matches": m_count, "deliveries": d_count}
    except Exception as exc:
        return {"status": "busy", "note": "Database currently syncing in background", "error": str(exc)}


@router.get("/api/datasets/2026-schedule")
def get_2026_schedule():
    return {"status": "unavailable", "fixtures": [], "reason": "Verified season schedule provider not connected"}


@router.get("/api/players/{player_id}/history")
def get_player_history_endpoint(player_id: str):
    """Retired endpoint - no shipped fixture data."""
    raise HTTPException(status_code=410, detail="Endpoint retired; no shipped fixture data")


@router.get("/api/matchups")
def get_battle_matrix():
    """Retired endpoint - no shipped fixture data."""
    raise HTTPException(status_code=410, detail="Endpoint retired; no shipped fixture data")


@router.get("/api/matchups/{batter_id}/{bowler_id}")
def get_specific_matchup(batter_id: str, bowler_id: str):
    """Retired endpoint - no shipped fixture data."""
    raise HTTPException(status_code=410, detail="Endpoint retired; no shipped fixture data")


@router.get("/api/teams")
@router.get("/api/teams/portfolio")
def get_grand_league_teams():
    """Never return a historical fixed-opponent fantasy portfolio."""
    raise HTTPException(
        410,
        "Legacy fixed-match portfolio retired. Use /api/ortools/optimize with an explicitly connected fixture and confirmed XI.",
    )


@router.get("/api/data")
def get_data():
    raise HTTPException(410, "Archived report removed from production API; select a connected fixture")


@router.get("/api/cricketdata/live")
def get_cricketdata_live():
    raise HTTPException(410, "Commercial provider retired; use open fixture discovery")


@router.get("/api/ortools/ten-scenarios")
def get_ten_scenarios():
    """Retired endpoint - no shipped fixture data."""
    raise HTTPException(status_code=410, detail="Endpoint retired; no shipped fixture data")


@router.get("/api/sportmonks/livescores")
@router.get("/api/sportmonks/fixture/{fixture_id}")
@router.get("/api/roanuz/match/{match_key}")
@router.get("/api/roanuz/fantasy-points/{match_key}")
def retired_commercial_provider(fixture_id: Optional[str] = None, match_key: Optional[str] = None):
    raise HTTPException(410, "Commercial provider retired; open data only")
