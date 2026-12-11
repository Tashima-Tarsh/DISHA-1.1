"""Match discovery, ingestion, venue, Cricsheet, live feed, and state routes."""
from __future__ import annotations

import json
import time
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import ValidationError

from ..admin_auth import require_admin
from ..cricsheet import CricsheetDatabase
from ..db_paths import resolve_t20_db_path, resolve_wt20_db_path
from ..live_feed import fetch_espn_cricinfo_live_matches, get_fixture_toss_feed
from ..match_catalog import UnknownMatchError
from ..ortools_optimizer import ORToolsCricketOptimizer
from ..rain_model import RainReducedOversEngine

router = APIRouter(tags=["matches"])


@router.get("/api/sync/daily-matches")
def get_daily_synced_matches(force_refresh: bool = False):
    """Discovers and synchronizes all live, upcoming, and completed matches across all formats."""
    from ..daily_match_sync import get_daily_match_sync_engine

    engine = get_daily_match_sync_engine()
    matches = engine.discover_daily_matches(force_refresh=force_refresh)
    return {
        "status": "success",
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "count": len(matches),
        "matches": matches,
    }


@router.get("/api/sync/match-commentary/{match_id}")
def get_match_commentary_and_scorecard(match_id: str, _authorized: None = Depends(require_admin)):
    from ..daily_match_sync import get_daily_match_sync_engine

    data = get_daily_match_sync_engine().fetch_live_commentary_and_scorecard(match_id)
    return {"status": data["status"], "data": data}


@router.get("/api/venues")
def get_all_venue_pitch_intelligence():
    """Returns detailed pitch, soil physics, boundary geometry, par scores, and player records across venues."""
    from ..venue_pitch_intelligence import VenuePitchIntelligenceEngine

    engine = VenuePitchIntelligenceEngine()
    return {
        "status": "success",
        "venues": engine.generate_full_report(),
    }


@router.get("/api/venues/{venue_query}")
def get_single_venue_pitch_intelligence(venue_query: str):
    """Queries detailed pitch intelligence for a specific venue."""
    from ..venue_pitch_intelligence import VenuePitchIntelligenceEngine

    engine = VenuePitchIntelligenceEngine()
    spec = engine.get_venue_specs(venue_query)
    if not spec:
        raise HTTPException(status_code=404, detail=f"Venue '{venue_query}' not found")
    leaderboard = engine.query_venue_leaderboard(spec.venue_name)
    return {
        "status": "success",
        "specs": asdict(spec),
        "verified_leaderboard": leaderboard,
    }


@router.get("/api/match/current")
def get_current_match(match_id: Optional[str] = None):
    """Returns official metadata, pitch assessment, venue dimensions, and playing conditions."""
    from ..universal_engine import get_universal_engine

    state = get_universal_engine().get_unified_state(match_id)
    return {
        "status": "success",
        "match": state["match"],
        "series": state["match"]["name"],
        "format": state["match"]["format"],
        "venue": state["match"]["venue"],
        "pitch_report": {
            "surface_state": state["match"]["venue"].get("pitch_nature", "Standard surface"),
            "dew_expectation": f"Dew factor: {state['match']['venue'].get('dew_factor', 0.28)}",
            "average_first_innings": state["match"]["venue"].get("avg_first_innings", 142.0),
            "chasing_win_rate": state["match"]["venue"].get("chasing_win_pct", 58.0),
            "powerplay_overs": 6.0,
            "total_overs": 20,
        },
        "status_label": state["match"]["status"],
    }


@router.post("/api/match/ingest")
def ingest_match_endpoint(payload: Dict[str, Any] = Body(...), _authorized: None = Depends(require_admin)):
    """Dynamically ingests ANY new match or custom playing XIs."""
    from .. import web_app as _web_app
    from ..universal_engine import get_universal_engine

    engine = get_universal_engine()
    try:
        state = engine.ingest_match(payload)
    except (ValidationError, ValueError, TypeError) as exc:
        raise HTTPException(422, str(exc)) from exc
    _web_app._STATE_CACHES.clear()
    _web_app._STATE_CACHE_TIMES.clear()
    return state


@router.get("/api/matches")
@router.get("/api/catalog")
def get_matches_catalog():
    from ..universal_engine import get_universal_engine

    matches = get_universal_engine().list_available_matches()
    return {"matches": matches, "count": len(matches)}


@router.get("/api/players")
def get_all_players_intelligence(match_id: Optional[str] = None):
    """Retrieves all verified players across the fixture with hierarchical projections."""
    from ..universal_engine import get_universal_engine

    state = get_universal_engine().get_unified_state(match_id)
    return {
        "status": "success",
        "count": len(state["players"]),
        "target_match": state["match"]["name"],
        "players": state["players"],
    }


@router.get("/api/state")
def get_full_state(
    match_id: Optional[str] = None,
    overs: int = Query(20, ge=5, le=20),
    force_refresh: bool = False,
):
    """Selected fixture with overs-dependent heuristic projections and constrained lineups."""
    from .. import web_app as _web_app
    from ..providers import UnifiedCricketDataHub
    from ..universal_engine import get_universal_engine

    selected_id = match_id or get_universal_engine()._active_match_id
    if not selected_id:
        raise UnknownMatchError("Select a connected fixture before requesting state")
    clean_id = selected_id.removeprefix("display_")
    cache_key = f"{clean_id}_{overs}"
    now = time.time()
    if (
        not force_refresh
        and cache_key in _web_app._STATE_CACHES
        and now - _web_app._STATE_CACHE_TIMES.get(cache_key, 0) < _web_app._STATE_CACHE_TTL
    ):
        return {**_web_app._STATE_CACHES[cache_key], "cached": True}

    meta, players = _web_app.resolve_match_players(clean_id)
    venue = meta.get("venue", {})
    opt = ORToolsCricketOptimizer(players)
    lineups = opt.generate_grand_league_portfolio(
        num_teams=5,
        min_differentials_per_team=3,
        max_overlap_between_teams=8,
        credit_strategy="79-85",
        venue_conditions=venue,
        overs=overs,
    )
    providers = [
        dict(info, id=pid, name=info.get("info", {}).get("name", pid))
        for pid, info in UnifiedCricketDataHub().get_providers_status().items()
    ]
    battles = get_universal_engine()._build_battle_matrix([p.model_dump() for p in opt.players], meta)
    result = {
        "status": "success",
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "cached": False,
        "match": meta,
        "overs": overs,
        "rain_constraints": RainReducedOversEngine.get_over_constraints(overs),
        "players": [p.model_dump() for p in opt.players],
        "lineups": [lineup.model_dump() for lineup in lineups],
        "solver_status": "success" if len(lineups) == 5 else ("partial" if lineups else "infeasible"),
        "battles": battles,
        "venue_players": [],
        "providers": providers,
        "live_matches": [],
        "data_provenance": {
            "fixture": meta.get("data_provenance", "USER_SUPPLIED_UNVERIFIED"),
            "projections": "UNCALIBRATED_HEURISTIC",
            "battles": "LOCAL_ARCHIVE" if battles else "UNAVAILABLE",
        },
    }
    _web_app._STATE_CACHES[cache_key] = result
    _web_app._STATE_CACHE_TIMES[cache_key] = now
    return result


@router.get("/api/venue/player-stats")
def get_venue_player_stats(venue: str = Query(..., min_length=2, max_length=160)):
    """Returns verified historical player statistics at the specified venue from DuckDB."""
    from .. import web_app as _web_app

    battles_engine = _web_app.get_battles_engine()
    records = battles_engine.get_venue_player_telemetry(venue)
    return {
        "status": "success",
        "venue": venue,
        "count": len(records),
        "records": records,
    }


@router.get("/api/series/fixtures")
def get_series_fixtures():
    """Returns all unique fixtures in the bilateral series with real venue and match metadata."""
    from ..universal_engine import get_universal_engine

    return {"fixtures": get_universal_engine().list_available_matches()}


@router.get("/api/cricsheet/matches")
def get_cricsheet_matches():
    db = CricsheetDatabase()
    return {"matches": db.list_matches()[:25]}


@router.post("/api/cricsheet/load/{match_id}")
def load_cricsheet_match_endpoint(match_id: str, _authorized: None = Depends(require_admin)):
    """Archive scorecards are evidence, not a source of fantasy credits or roles."""
    raise HTTPException(
        503,
        "Historical Cricsheet records lack verified fantasy roles and credits. Use Match Setup to supply the complete real fantasy roster.",
    )


@router.get("/api/cricsheet/scorecard/{match_id}")
def get_original_cricsheet_scorecard(match_id: str):
    """Serve original historical observations without inventing fantasy metadata."""
    if not match_id.isdecimal():
        raise HTTPException(422, "Cricsheet match ID must be numeric")
    db = CricsheetDatabase()
    path = db.matches_dir / f"{match_id}.json"
    if not path.is_file():
        raise HTTPException(404, "Historical scorecard unavailable in local archive")
    return {
        "match_id": match_id,
        "source": "Cricsheet",
        "observation_type": "HISTORICAL_ARCHIVE",
        "fantasy_credits_available": False,
        "scorecard": json.loads(path.read_text(encoding="utf-8")),
    }


@router.get("/api/live/matches")
def get_live_matches():
    """Provider match references are not attested playing XIs."""
    matches = fetch_espn_cricinfo_live_matches()
    return {
        "status": "success" if matches else "unavailable",
        "data_provenance": "ESPN_REFERENCE_UNVERIFIED" if matches else "UNAVAILABLE",
        "count": len(matches),
        "matches": matches,
        "roster_confirmation": "INDEPENDENT_SOURCE_REQUIRED",
    }


@router.post("/api/live/load/{match_id}")
def load_live_match_endpoint(match_id: str, _authorized: None = Depends(require_admin)):
    raise HTTPException(
        503,
        "Automatic XI ingestion disabled: provider evidence does not include verified playing XIs, fantasy roles and credits. Submit a complete real fixture through authorized Match Setup.",
    )


@router.get("/api/live/toss-feed")
def get_live_toss_feed(match_id: str):
    """Returns manually attested toss fields for the selected connected fixture."""
    feed = get_fixture_toss_feed(match_id=match_id)
    return {
        "status": "user_attested_not_provider_verified",
        "feed": feed,
    }


@router.get("/api/duckdb/deliveries")
def get_duckdb_deliveries(
    limit: int = 100,
    phase: str = "ALL",
    batter: str = "",
    bowler: str = "",
    match_id: str = "",
):
    """Returns real ball-by-ball records from the DuckDB columnar engine filtered by match_id, phase, and player."""
    import duckdb

    db_path = resolve_wt20_db_path()
    if not db_path.exists():
        alt = resolve_t20_db_path()
        if alt.exists():
            db_path = alt
    if not db_path.exists():
        return {"status": "error", "message": "Database not found", "deliveries": []}
    try:
        con = duckdb.connect(str(db_path), read_only=True)
        query = """SELECT match_id, innings, over, ball, batter, bowler, non_striker,
                          runs_batter, runs_extras, runs_total, is_wicket, wicket_type,
                          player_dismissed,
                          CASE WHEN over < 6 THEN 'pp' WHEN over < 16 THEN 'mid' ELSE 'death' END as phase
                   FROM deliveries WHERE 1=1"""
        params = []
        if match_id:
            query += " AND CAST(match_id AS VARCHAR) = ?"
            params.append(str(match_id))
        if phase and phase != "ALL":
            p_val = "pp" if "power" in phase.lower() or phase.lower() == "pp" else ("death" if "death" in phase.lower() else "mid")
            query += " AND (CASE WHEN over < 6 THEN 'pp' WHEN over < 16 THEN 'mid' ELSE 'death' END) = ?"
            params.append(p_val)
        if batter:
            query += " AND LOWER(batter) LIKE ?"
            params.append(f"%{batter.lower()}%")
        if bowler:
            query += " AND LOWER(bowler) LIKE ?"
            params.append(f"%{bowler.lower()}%")
        query += f" LIMIT {min(500, max(1, limit))}"

        rows = con.execute(query, params).fetchall()
        cols = [
            "match_id", "innings", "over", "ball", "batter", "bowler", "non_striker",
            "runs_batter", "runs_extras", "runs_total", "is_wicket", "wicket_type",
            "player_dismissed", "phase",
        ]
        deliveries = [dict(zip(cols, r)) for r in rows]
        con.close()
        return {"status": "success", "count": len(deliveries), "deliveries": deliveries}
    except Exception as exc:
        return {"status": "error", "message": str(exc), "deliveries": []}


@router.get("/api/player/resolve")
def resolve_player_identity(query: str = "S. Samson"):
    """Maps unstructured or messy names from Cricbuzz/Dream11 to canonical Cricsheet registry IDs."""
    from ..player_resolver import CanonicalPlayerResolver

    resolver = CanonicalPlayerResolver()
    return resolver.resolve(query)


@router.get("/api/hub/unified-match")
def get_unified_live_match(
    match_id: str = Query(..., min_length=1, max_length=128),
    _authorized: None = Depends(require_admin),
):
    from ..providers import UnifiedCricketDataHub

    return UnifiedCricketDataHub().fetch_unified_live_match(match_id)
