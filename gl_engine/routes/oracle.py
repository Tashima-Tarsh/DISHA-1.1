"""Pitch telemetry guards, matchup H2H/DLS, and oracle routes."""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, HTTPException, Query

router = APIRouter(tags=["oracle"])


@router.get("/api/pitch/hawkeye")
def get_pitch_hawkeye(bowler_type: str = "Pace"):
    """No observed tracking feed is configured; never export model assumptions as Hawk-Eye."""
    raise HTTPException(503, "Observed ball-tracking measurements unavailable; no substitute trajectories generated")


@router.get("/api/pitch/boundary-geometry")
def get_pitch_boundaries():
    """Boundary distances and hit probabilities require sourced venue measurements."""
    raise HTTPException(503, "Verified boundary dimensions unavailable; simulated geometry withheld")


@router.get("/api/pitch/degradation")
def get_pitch_degradation(over: float = 10.0, innings: int = 2):
    """Do not market heuristic pitch wear and dew values as observations."""
    raise HTTPException(503, "Observed pitch-wear telemetry unavailable; model-only estimates withheld")


@router.get("/api/matchups/h2h")
def get_matchup_h2h(batter: str = Query(..., min_length=1), bowler: str = Query(..., min_length=1)):
    from ..player_battles_mcp import PlayerBattlesMCPEngine

    res = PlayerBattlesMCPEngine().query_h2h_battle(batter, bowler)
    return res.model_dump() if res else {"status": "no_data"}


@router.get("/api/matchups/dls")
def get_dls_target(
    first_runs: int = 180,
    first_overs: int = 20,
    second_overs: int = 15,
    wickets_lost: int = 0,
):
    from ..player_battles_mcp import PlayerBattlesMCPEngine

    return PlayerBattlesMCPEngine().compute_dls_target(first_runs, first_overs, second_overs, wickets_lost)


@router.get("/api/oracle/win-probability")
def get_win_probability(
    target: int = Query(..., ge=1),
    current: int = Query(..., ge=0),
    balls_left: int = Query(..., ge=0),
    wickets_left: int = Query(..., ge=0, le=10),
):
    from ..datasets_2026 import CricOracle2026

    return CricOracle2026.calculate_win_probability(target, current, balls_left, wickets_left)


@router.get("/api/oracle/projected-score")
def get_projected_score(
    current_runs: int = Query(..., ge=0),
    overs: float = Query(..., ge=0),
    wickets_lost: int = Query(..., ge=0, le=10),
):
    from ..datasets_2026 import CricOracle2026

    return CricOracle2026.forecast_final_innings_score(current_runs, overs, wickets_lost)


@router.get("/api/oracle/value-bets")
def get_oracle_value_bets(match_id: Optional[str] = None):
    return {
        "status": "unavailable",
        "platform": "THENITISHKR-SPORTS",
        "reason": "No licensed bookmaker lines or independently validated market probabilities",
        "count": 0,
        "elite_count": 0,
        "strong_count": 0,
        "avg_edge_pct": None,
        "bets": [],
    }


@router.get("/api/oracle/player-props")
def get_oracle_player_props(match_id: Optional[str] = None):
    from .. import web_app as _web_app

    if match_id:
        _web_app.resolve_match_players(match_id)
    return {
        "status": "unavailable",
        "platform": "THENITISHKR-SPORTS",
        "reason": "No real player-prop lines or independently calibrated projections",
        "count": 0,
        "props": [],
    }


@router.get("/api/oracle/teams")
def get_oracle_teams():
    from ..universal_engine import get_universal_engine

    engine = get_universal_engine()
    teams = {
        side.get("name")
        for match in engine._matches.values()
        for side in match.get("teams", {}).values()
        if isinstance(side, dict) and side.get("name")
    }
    return {"teams": sorted(teams)}


@router.get("/api/oracle/team-phase/{team_name}")
def get_oracle_team_phase(team_name: str):
    raise HTTPException(503, "Verified historical phase statistics unavailable for this team")
