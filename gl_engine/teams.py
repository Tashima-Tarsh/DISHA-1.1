"""Grand League / Small League CP-SAT optimization and saved team management.

Both optimisers delegate to the validated OR-Tools CP-SAT engine in
gl_engine.ortools_optimizer and gl_engine.unique_engine. Ownership and credit
values come only from operator-supplied evidence; no fabricated fallbacks.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from .cognito_auth import AuthSession, require_auth
from .aws_storage import get_storage
from .config import DEFAULT_CONSTRAINTS
from .models import Player
from .provenance import unverified_provenance
from .match_workflow import confirmed_roster
from .ortools_optimizer import ORToolsCricketOptimizer

router = APIRouter(prefix="/api/v1/lineup", tags=["lineup-optimization"])


class OptimizeRequest(BaseModel):
    match_id: str = Field(min_length=1)
    mode: str = Field(default="grand_league")  # grand_league | small_league
    teams: int = Field(default=1, ge=1, le=5)
    max_overlap: int = Field(default=8, ge=0, le=11)
    credit_strategy: str = Field(default="registered")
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
    # League size from the contest screenshot (e.g. 2, 6, 100, 700000).
    # Drives differential requirements; None keeps mode-based defaults.
    spots: Optional[int] = Field(default=None, ge=1)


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
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")
    payload = state.get("payload", {})
    roster = confirmed_roster(state, request.match_id, session.user_sub)
    if any(p.get("projected_points") is None for p in roster):
        raise HTTPException(409, "Supply projections for every confirmed player")
    players = [Player(**p) for p in roster]
    cap = payload["fantasy_credits"]
    bands = {"79-85": (79, 85), "87-89": (87, 89), "90-95": (90, 95), "registered": (0, cap)}
    if request.credit_strategy not in bands:
        raise HTTPException(422, "Unknown credit strategy")
    low, high = bands[request.credit_strategy]
    low = request.min_credits if request.min_credits is not None else low
    high = min(cap, request.max_credits if request.max_credits is not None else high)
    if not 0 <= low <= high:
        raise HTTPException(422, "Invalid credit limits")

    opt = ORToolsCricketOptimizer(players)

    locked_list = [x.strip() for x in (request.locked or "").split(",") if x.strip()]
    excluded_list = [x.strip() for x in (request.excluded or "").split(",") if x.strip()]
    required = set(locked_list) | ({request.captain, request.vice_captain} - {"AUTO"})
    if not required <= {p.id for p in players}:
        raise HTTPException(422, "Locked players and captains must be confirmed starters")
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

    mode_label = request.mode
    if mode_label not in {"small_league", "grand_league"}:
        raise HTTPException(422, "Unknown league mode")
    differentials = request.min_differentials
    if differentials is None:
        if request.spots is not None and request.spots <= 10:
            differentials = 0  # small/private league: chalk, no differentials needed
        elif request.spots is not None and request.spots <= 100:
            differentials = 1
        else:
            differentials = 1 if mode_label == "small_league" else 3
    lineups = opt.generate_grand_league_portfolio(
        num_teams=request.teams, min_differentials_per_team=differentials,
        max_overlap_between_teams=request.max_overlap, min_credits=low, max_credits=high,
        venue_conditions={"name": payload["venue"]}, custom_scenarios=custom_scenarios,
        spots=request.spots or 700000,
        risk_mode="BALANCED" if mode_label == "small_league" else request.risk,
        overs=request.overs, locked_player_ids=locked_list,
        excluded_player_ids=excluded_list, player_exposure_limits=exposure_limits,
    )

    if not lineups:
        raise HTTPException(status_code=409, detail="No feasible lineups satisfy the requested constraints")

    lineup_dicts = []
    for l in lineups:
        d = l.model_dump(mode="json")
        for player in [*d["players"], d["captain"], d["vice_captain"]]:
            if not player["ownership_available"]:
                player["projected_ownership"] = None
                for metric in ("total_ownership_sum", "differential_count", "csp", "mnc_summary", "cvc_combo_type"):
                    d[metric] = None
        d["mode"] = mode_label
        d["match_id"] = request.match_id
        d["generated_at"] = datetime.now(timezone.utc).isoformat()
        d["provenance"] = unverified_provenance().model_dump(mode="json")
        lineup_dicts.append(d)

    # Rank Top-N portfolio by projected points (incl. C 2x / VC 1.5x bonus
    # already folded into Lineup.projected_points by the optimizer).
    # This is a model ranking of OUR projections, not a calibrated
    # Dream11 contest rank -- rank_one_claim stays None.
    lineup_dicts.sort(key=lambda d: d.get("projected_points") or 0.0, reverse=True)
    for rank, d in enumerate(lineup_dicts, start=1):
        d["rank"] = rank
        d["ranking_basis"] = "projected_points_desc"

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
    request.mode = "grand_league"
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
        "Selection uses supplied point projections. Joint outcomes and field duplication are not estimated."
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
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    roster = confirmed_roster(state, request.match_id, session.user_sub)
    by_id = {p["id"]: p for p in roster}
    lineup = request.lineup_payload
    try:
        ids = [p["id"] for p in lineup["players"]]
        leaders = {lineup["captain"]["id"], lineup["vice_captain"]["id"]}
        selected = [by_id[pid] for pid in ids]
        credits = round(sum(p["credits"] for p in selected), 1)
        roles_valid = all(
            getattr(DEFAULT_CONSTRAINTS, f"min_{role.lower()}")
            <= sum(p["role"] == role for p in selected)
            <= getattr(DEFAULT_CONSTRAINTS, f"max_{role.lower()}")
            for role in ("WK", "BAT", "AR", "BOWL")
        )
        teams_valid = all(
            DEFAULT_CONSTRAINTS.min_players_per_team
            <= sum(p["team"] == side for p in selected)
            <= min(DEFAULT_CONSTRAINTS.max_players_per_team, 10)
            for side in {p["team"] for p in selected}
        )
        valid = (lineup.get("match_id") == request.match_id and len(ids) == len(set(ids)) == 11
                 and len(leaders) == 2 and leaders <= set(ids)
                 and credits == request.credits_consumed <= state["payload"]["fantasy_credits"]
                 and roles_valid and teams_valid
                 and all(p["team"] == by_id[p["id"]]["team"] for p in lineup["players"]))
    except (KeyError, TypeError):
        valid = False
    if not valid:
        raise HTTPException(422, "Invalid lineup for this match and confirmed XI")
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
