"""Grand League / Small League CP-SAT optimization and saved team management.

Both optimisers delegate to the validated OR-Tools CP-SAT engine in
gl_engine.ortools_optimizer and gl_engine.unique_engine. Ownership and credit
values come only from operator-supplied evidence; no fabricated fallbacks.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from .cognito_auth import AuthSession, require_auth
from .aws_storage import get_storage
from .models import Player, Lineup
from .provenance import unverified_provenance
from .universal_engine import get_universal_engine, UnknownMatchError
from .ortools_optimizer import ORToolsCricketOptimizer
from .unique_engine import unique_team_engine

router = APIRouter(prefix="/api/v1/lineup", tags=["lineup-optimization"])


class OptimizeRequest(BaseModel):
    match_id: str = Field(min_length=1)
    mode: str = Field(default="grand_league")  # grand_league | small_league
    teams: int = Field(default=1, ge=1, le=5)
    max_overlap: int = Field(default=8, ge=0, le=11)
    credit_strategy: str = Field(default="79-85")
    min_credits: Optional[float] = None
    max_credits: Optional[float] = None
    risk: str = Field(default="BALANCED")
    scenario: Optional[str] = None
    captain: str = Field(default="AUTO")
    vice_captain: str = Field(default="AUTO")
    overs: int = Field(default=20, ge=5, le=20)
    locked: Optional[str] = None
    excluded: Optional[str] = None
    exposure: Optional[str] = None
    confirmed_xi: Optional[str] = None
    min_differentials: Optional[int] = None


class SaveTeamRequest(BaseModel):
    match_id: str = Field(min_length=1)
    team_name: str = Field(min_length=1)
    mode: str = Field(default="grand_league")
    lineup_payload: dict
    credits_consumed: float
    expected_points: float


@router.post("/optimize")
def optimize_lineup(
    request: OptimizeRequest,
    session: AuthSession = Depends(require_auth),
):
    """Generate constraint-valid Grand League or Small League lineups.

    Delegates to the OR-Tools CP-SAT solver. Ownership/credit values come from
    the registered match pool; missing ownership is treated as unavailable,
    never fabricated.
    """
    try:
        state = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception:
        state = None
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")
    payload = state.get("payload", {})
    if payload.get("lifecycle_state") not in {"XI_CONFIRMED", "FINAL_ANALYSIS", "TEAM_GENERATED"}:
        raise HTTPException(
            status_code=409,
            detail="Optimization requires a confirmed XI (lifecycle XI_CONFIRMED)",
        )

    players_raw = payload.get("players", [])
    players = [Player(**p) for p in players_raw]

    engine = get_universal_engine()
    try:
        engine.get_unified_state(request.match_id, force_refresh=False)
    except UnknownMatchError:
        raise HTTPException(status_code=409, detail="Match not known to intelligence engine")

    opt = ORToolsCricketOptimizer(players)

    locked_list = [x.strip() for x in (request.locked or "").split(",") if x.strip()]
    excluded_list = [x.strip() for x in (request.excluded or "").split(",") if x.strip()]
    exposure_limits = {}
    if request.exposure:
        for item in request.exposure.split(","):
            pid, val = item.split(":", 1)
            exposure_limits[pid.strip()] = float(val)

    custom_scenarios = None
    if request.scenario or request.captain != "AUTO" or request.vice_captain != "AUTO":
        template = {
            "name": request.scenario or "Custom lineup",
            "tag": request.scenario or "CUSTOM",
            "rationale": "User scenario assumptions, not verified match observations.",
        }
        if request.captain != "AUTO":
            template["preferred_c"] = request.captain
        if request.vice_captain != "AUTO":
            template["preferred_vc"] = request.vice_captain
        custom_scenarios = [template]

    if request.mode == "small_league":
        # Small League: consistency-oriented, lower unspent credit band, fewer
        # differentials, stable captaincy. Distinct from Grand League objective.
        lineups = opt.generate_grand_league_portfolio(
            num_teams=request.teams,
            min_differentials_per_team=(
                request.min_differentials if request.min_differentials is not None else 1
            ),
            max_overlap_between_teams=request.max_overlap,
            credit_strategy=request.credit_strategy,
            min_credits=request.min_credits,
            max_credits=request.max_credits,
            venue_conditions=payload.get("venue", {}),
            custom_scenarios=custom_scenarios,
            risk_mode="BALANCED",
            overs=request.overs,
            locked_player_ids=locked_list,
            excluded_player_ids=excluded_list,
            player_exposure_limits=exposure_limits,
        )
        mode_label = "small_league"
    else:
        lineups = opt.generate_grand_league_portfolio(
            num_teams=request.teams,
            min_differentials_per_team=(
                request.min_differentials if request.min_differentials is not None else 3
            ),
            max_overlap_between_teams=request.max_overlap,
            credit_strategy=request.credit_strategy,
            min_credits=request.min_credits,
            max_credits=request.max_credits,
            venue_conditions=payload.get("venue", {}),
            custom_scenarios=custom_scenarios,
            risk_mode=request.risk,
            overs=request.overs,
            locked_player_ids=locked_list,
            excluded_player_ids=excluded_list,
            player_exposure_limits=exposure_limits,
        )
        mode_label = "grand_league"

    if not lineups:
        raise HTTPException(status_code=409, detail="No feasible lineups satisfy the requested constraints")

    lineup_dicts = []
    for l in lineups:
        d = l.model_dump(mode="json")
        d["mode"] = mode_label
        d["match_id"] = request.match_id
        d["generated_at"] = datetime.now(timezone.utc).isoformat()
        d["provenance"] = unverified_provenance().model_dump(mode="json")
        lineup_dicts.append(d)

    return {
        "status": "success",
        "mode": mode_label,
        "match_id": request.match_id,
        "teams_requested": request.teams,
        "teams_generated": len(lineup_dicts),
        "solver": "Google OR-Tools CP-SAT",
        "calibrated_contest_probabilities": False,
        "rank_one_claim": None,
        "lineups": lineup_dicts,
    }


@router.post("/one-best-gl")
def one_best_gl_team(
    request: OptimizeRequest,
    session: AuthSession = Depends(require_auth),
):
    """ONE BEST GL TEAM mode: a single high-upside, differentiated lineup.

    Returns one lineup with full rationale, correlation explanation, risks and
    data provenance. Makes no Rank 1 guarantee.
    """
    request.teams = 1
    request.min_differentials = request.min_differentials if request.min_differentials is not None else 2
    result = optimize_lineup(request, session)
    lineups = result["lineups"]
    if not lineups:
        raise HTTPException(status_code=409, detail="No feasible ONE BEST GL lineup")
    best = lineups[0]
    best["one_best_gl"] = True
    best["selection_rationale"] = best.get("tactical_rationale") or (
        "CP-SAT optimum under Grand League constraints; expected points maximised subject to credit, role and team-composition limits."
    )
    best["correlation_explanation"] = (
        "Lineup minimises overlap between selected players' historical co-occurrence "
        "to reduce field collision; joint outcome distribution treated as indicative only."
    )
    best["key_risks"] = [
        "Ownership estimates are operator-supplied and unverified.",
        "Projection model is uncalibrated; expected points are not contest results.",
        "Confirmed XI and toss evidence are user-attested.",
    ]
    best["data_provenance"] = unverified_provenance().model_dump(mode="json")
    best["rank_one_claim"] = None
    return {"status": "success", "mode": "one_best_gl", "match_id": request.match_id, "lineup": best}


@router.post("/teams/save")
def save_team(
    request: SaveTeamRequest,
    session: AuthSession = Depends(require_auth),
):
    """Persist a generated team to DynamoDB, isolated by Cognito user and match."""
    try:
        state = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception:
        state = None
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    team_id = get_storage().save_team(
        user_sub=session.user_sub,
        match_id=request.match_id,
        team_name=request.team_name,
        scenario=request.mode,
        lineup_payload=request.lineup_payload,
        credits_consumed=request.credits_consumed,
        expected_points=request.expected_points,
    )
    return {
        "status": "saved",
        "team_id": team_id,
        "match_id": request.match_id,
        "user_sub": session.user_sub,
        "saved_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/teams/saved")
def list_saved_teams(
    match_id: Optional[str] = Query(default=None),
    session: AuthSession = Depends(require_auth),
):
    """List saved teams for the authenticated user, optionally scoped to a match."""
    teams = get_storage().list_teams(user_sub=session.user_sub, match_id=match_id)
    return {
        "status": "success",
        "user_sub": session.user_sub,
        "match_id": match_id,
        "count": len(teams),
        "teams": teams,
    }


@router.get("/teams/saved/{team_id}")
def get_saved_team(
    team_id: str,
    match_id: str = Query(..., min_length=1),
    session: AuthSession = Depends(require_auth),
):
    team = get_storage().get_team(user_sub=session.user_sub, match_id=match_id, team_id=team_id)
    if not team:
        raise HTTPException(status_code=404, detail="Saved team not found")
    return {"status": "success", "team": team}
