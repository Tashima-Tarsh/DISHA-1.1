"""Data fusion and live 30-minute toss/lineup trigger routes."""
from __future__ import annotations

import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, HTTPException

from ..admin_auth import require_admin

router = APIRouter(tags=["fusion"])


@router.get("/api/fusion/status")
def get_data_fusion_status():
    """Returns data fusion pipeline status, repository freshness, and parquet row counts."""
    import pandas as pd

    from ..data_fusion import PROCESSED_DIR

    freshness_file = PROCESSED_DIR / "data_as_of.json"
    freshness: Dict[str, Any] = {}
    if freshness_file.exists():
        try:
            with open(freshness_file, "r", encoding="utf-8") as f:
                freshness = json.load(f)
        except Exception:
            freshness = {"status": "error_reading_json"}

    matchups_file = PROCESSED_DIR / "player_matchups.parquet"
    venues_file = PROCESSED_DIR / "venue_profiles.parquet"

    matchups_count = 0
    venues_count = 0
    read_errors: Dict[str, str] = {}
    if matchups_file.exists():
        try:
            matchups_count = len(pd.read_parquet(matchups_file, columns=["batter_id"]))
        except Exception as exc:
            read_errors["player_matchups_parquet"] = type(exc).__name__
    if venues_file.exists():
        try:
            venues_count = len(pd.read_parquet(venues_file, columns=["venue_name"]))
        except Exception as exc:
            read_errors["venue_profiles_parquet"] = type(exc).__name__

    return {
        "status": "degraded" if read_errors else "success",
        "matchups_indexed": matchups_count,
        "venues_profiled": venues_count,
        "freshness": freshness,
        "read_errors": read_errors,
        "processed_dir": str(PROCESSED_DIR),
        "artifacts_present": {
            "player_matchups_parquet": matchups_file.exists(),
            "venue_profiles_parquet": venues_file.exists(),
            "data_as_of_json": freshness_file.exists(),
        },
    }


@router.post("/api/fusion/run-pipeline")
def run_data_fusion_pipeline_endpoint(_authorized: None = Depends(require_admin)):
    """Manually triggers the full data fusion ingestion and feature engineering pipeline."""
    from ..data_fusion import data_fusion_pipeline

    result = data_fusion_pipeline.run_full_pipeline()
    return {"status": "success", "result": result}


@router.get("/api/trigger/status/{match_id}")
def get_live_trigger_status(match_id: str):
    """Retrieves the current state machine status (SCHEDULED, TOSS_PENDING, TOSS_DONE, LINEUP_LOCKED, LIVE)."""
    from ..live_toss_trigger import live_toss_trigger

    state = live_toss_trigger.get_state(match_id)
    return {"status": "success", "trigger_state": state}


@router.post("/api/trigger/simulate-toss/{match_id}")
def trigger_simulate_toss(
    match_id: str,
    payload: Dict[str, Any] = Body(...),
    _authorized: None = Depends(require_admin),
):
    """Simulates live toss detection, sets TOSS_DONE, and applies tactical score adjustments."""
    from ..live_toss_trigger import live_toss_trigger

    toss_winner = str(payload.get("toss_winner") or "").strip()
    toss_decision = str(payload.get("toss_decision") or "").strip().lower()
    if not toss_winner:
        raise HTTPException(422, "Explicit toss_winner is required; refusing default team.")
    if toss_decision not in {"bat", "bowl", "field"}:
        raise HTTPException(422, "toss_decision must be 'bat', 'bowl', or 'field'.")
    state = live_toss_trigger.handle_toss_detected(match_id, toss_winner, toss_decision)
    return {"status": "success", "message": "Toss registered. Projections updated.", "trigger_state": state}


@router.post("/api/trigger/simulate-lineup/{match_id}")
def trigger_simulate_lineup(
    match_id: str,
    payload: Optional[Dict[str, Any]] = Body(None),
    _authorized: None = Depends(require_admin),
):
    """Simulates confirmed 22-player lineup, locks roster, regenerates unique teams, and updates artifacts."""
    from ..live_toss_trigger import live_toss_trigger

    confirmed_players = payload.get("confirmed_players") if payload else None
    if not confirmed_players:
        raise HTTPException(422, "Provide 22 explicit confirmed players; a squad is not an XI")
    state = live_toss_trigger.handle_lineup_confirmed(match_id, confirmed_players)
    return {
        "status": "success",
        "message": "Lineup confirmed & locked. CP-SAT uniqueness optimizer executed.",
        "trigger_state": state,
    }


@router.post("/api/trigger/advance-cutoff/{match_id}")
def trigger_advance_cutoff(match_id: str, _authorized: None = Depends(require_admin)):
    """Advances match to T-5 min final cutoff (LIVE_SOON -> LIVE)."""
    from ..live_toss_trigger import live_toss_trigger

    live_toss_trigger.advance_to_live_soon(match_id)
    return {"status": "success", "trigger_state": live_toss_trigger.get_state(match_id)}


@router.get("/api/fusion/matchups/{batter_id}/{bowler_id}")
def get_h2h_matchup_detail(batter_id: str, bowler_id: str):
    """Retrieves specific batter vs bowler matchup row with Pitchnama tilt meter."""
    import pandas as pd

    from ..data_fusion import PROCESSED_DIR

    matchups_file = PROCESSED_DIR / "player_matchups.parquet"
    if not matchups_file.exists():
        raise HTTPException(404, "player_matchups.parquet not found. Run pipeline first.")

    df = pd.read_parquet(matchups_file)
    row = df[(df["batter_id"] == batter_id) & (df["bowler_id"] == bowler_id)]
    if row.empty:
        row = df[
            (df["batter_name"].str.contains(batter_id, case=False, na=False))
            & (df["bowler_name"].str.contains(bowler_id, case=False, na=False))
        ]

    if row.empty:
        return {
            "status": "not_found",
            "message": "No historical head-to-head encounters found between these players.",
            "upper_hand_tilt": 0.0,
            "tilt_verdict": "No Encounters (Neutral)",
        }

    return {"status": "success", "matchup": row.iloc[0].to_dict()}
