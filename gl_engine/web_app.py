"""Fixture-agnostic cricket intelligence API and optional analysis portal.
Only actively connected rosters may be optimized. Research output is uncalibrated.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .api_v1 import router as stable_api_router
from .intelligence.api import router as intelligence_router
from .match_catalog import MATCH_FILE_5TH, UnknownMatchError, get_match_data
from .models import Player
from .provenance import install_provenance
from .roster_safety import validate_roster
from .routes import ALL_ROUTERS
from .routes.optimization import get_ortools_lineups
from .routes.portal import extract_match_roster, get_portal_match_roster
from .security_middleware import (
    ContentSizeLimitMiddleware,
    IPRateLimiterMiddleware,
    SecurityHeadersMiddleware,
)
from .xgboost_model import XGBoostFantasyPredictor

APP_ENV = os.getenv("CRICKET_ENV", "development").lower()
if APP_ENV not in {"development", "production"}:
    raise RuntimeError("CRICKET_ENV must be development or production")
if APP_ENV == "production" and not os.getenv("CRICKET_ADMIN_TOKEN"):
    raise RuntimeError("Production ingestion requires CRICKET_ADMIN_TOKEN")

app = FastAPI(title="Cricket Mega Contest Intelligence Portal")

install_provenance(app)
app.include_router(intelligence_router)

# Required match workflow and team-management routers. Never hide broken
# authentication or storage wiring behind an apparently healthy application.
from .match_workflow import router as match_workflow_router
from .teams import router as teams_router

app.include_router(match_workflow_router)
app.include_router(teams_router)

ALLOWED_ORIGINS = [
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:8001",
    "http://127.0.0.1:8001",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:5174",
    "http://127.0.0.1:5174",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]
configured_origins = [x.strip() for x in os.getenv("CRICKET_ALLOWED_ORIGINS", "").split(",") if x.strip()]
if configured_origins:
    if "*" in configured_origins:
        raise RuntimeError("Use ALLOW_ALL_ORIGINS explicitly for nonproduction wildcard CORS")
    ALLOWED_ORIGINS = configured_origins
if os.getenv("ALLOW_ALL_ORIGINS", "false").lower() in ["true", "1"]:
    if APP_ENV == "production":
        raise RuntimeError("Wildcard CORS is forbidden in production")
    ALLOWED_ORIGINS = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=("*" not in ALLOWED_ORIGINS),
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ContentSizeLimitMiddleware, max_bytes=1_048_576)
app.add_middleware(IPRateLimiterMiddleware, requests_per_minute=240)
app.add_middleware(SecurityHeadersMiddleware)

MATCH_FILE = MATCH_FILE_5TH
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"

_STATE_CACHES: Dict[str, Dict[str, Any]] = {}
_STATE_CACHE_TIMES: Dict[str, float] = {}
_STATE_CACHE_TTL: float = 120.0

_PREDICTOR_INSTANCE: Optional[XGBoostFantasyPredictor] = None
_BATTLES_ENGINE_INSTANCE: Optional[Any] = None


def get_predictor() -> XGBoostFantasyPredictor:
    global _PREDICTOR_INSTANCE
    if _PREDICTOR_INSTANCE is None:
        _PREDICTOR_INSTANCE = XGBoostFantasyPredictor()
    return _PREDICTOR_INSTANCE


def get_battles_engine():
    global _BATTLES_ENGINE_INSTANCE
    if _BATTLES_ENGINE_INSTANCE is None:
        from .player_battles_mcp import PlayerBattlesMCPEngine

        _BATTLES_ENGINE_INSTANCE = PlayerBattlesMCPEngine()
    return _BATTLES_ENGINE_INSTANCE


def get_enriched_players(players_raw: List[Dict[str, Any]]) -> Tuple[List[Player], List[Dict[str, Any]]]:
    """Enriches players with zero-leakage XGBoost projections, ensuring optimizer and API receive identical values."""
    predictor = get_predictor()
    players_objs = [Player(**p) for p in players_raw]
    enriched_dicts = []
    for p in players_objs:
        pred = predictor.predict_player(p)
        p.projected_points = pred["mean_points"]
        p.ceiling_score = pred["ceiling_90th"]
        p.floor_score = pred["floor_10th"]
        p.stats.avg_fantasy_pts = pred["mean_points"]

        p_dict = p.model_dump()
        p_dict["projected_points"] = pred["mean_points"]
        p_dict["ceiling_score"] = pred["ceiling_90th"]
        p_dict["floor_score"] = pred["floor_10th"]
        if "stats" in p_dict and isinstance(p_dict["stats"], dict):
            p_dict["stats"]["avg_fantasy_pts"] = pred["mean_points"]
            p_dict["stats"]["ceiling_pts"] = pred["ceiling_90th"]
            p_dict["stats"]["floor_pts"] = pred["floor_10th"]
        enriched_dicts.append(p_dict)
    return players_objs, enriched_dicts


@app.exception_handler(UnknownMatchError)
async def unknown_match_handler(request: Request, exc: UnknownMatchError):
    return JSONResponse(status_code=409, content={"detail": str(exc)})


def resolve_match_players(match_id: Optional[str] = None):
    """One fixture resolver for state, optimization and exports; no default on unknown IDs."""
    from .universal_engine import get_universal_engine

    engine = get_universal_engine()
    selected_id = match_id or engine._active_match_id
    if not selected_id:
        raise UnknownMatchError("Select a connected fixture before requesting a roster")
    clean_id = selected_id.removeprefix("display_")
    if clean_id in engine._matches:
        meta = engine._matches[clean_id]
        raw = engine._profile_match_players(meta)
        validate_roster(raw)
        return meta, [Player(**p) for p in raw]
    data = get_match_data(clean_id)
    validate_roster(data["players"])
    players, _ = get_enriched_players(data["players"])
    return data["match_info"], players


def synthesize_bilateral_matchups(title: str, v_name: str):
    """Deprecated: DISHA-1.1 never manufactures fake bilateral player matchups."""
    return [], [], []


for _router in ALL_ROUTERS:
    app.include_router(_router)

app.include_router(stable_api_router)

if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Unknown API endpoint")
        no_cache_headers = {
            "Cache-Control": "no-cache, no-store, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        }
        if not full_path:
            return FileResponse(FRONTEND_DIST / "index.html", headers=no_cache_headers)

        try:
            target_path = (FRONTEND_DIST / full_path).resolve()
            if not target_path.is_relative_to(FRONTEND_DIST.resolve()):
                return FileResponse(FRONTEND_DIST / "index.html", headers=no_cache_headers)

            if target_path.exists() and target_path.is_file():
                if not full_path.endswith(".html"):
                    return FileResponse(target_path)
                return FileResponse(target_path, headers=no_cache_headers)
        except OSError as exc:
            import logging
            logging.getLogger(__name__).debug("Static asset fallback for %s (%s)", full_path, type(exc).__name__)

        return FileResponse(FRONTEND_DIST / "index.html", headers=no_cache_headers)


__all__ = [
    "app",
    "extract_match_roster",
    "get_battles_engine",
    "get_enriched_players",
    "get_ortools_lineups",
    "get_portal_match_roster",
    "get_predictor",
    "resolve_match_players",
    "synthesize_bilateral_matchups",
]

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
