"""Match preparation, toss/confirmed-XI lifecycle, and player intelligence APIs.

Every endpoint is scoped to an explicit match_id and authenticated Cognito user.
No fixture data leaks between matches or users. Historical evidence is sourced
from the local DuckDB archive; missing evidence is reported as unavailable,
never fabricated.
"""
from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Optional

from fastapi import APIRouter, Body, HTTPException, Query, Depends
from pydantic import BaseModel, Field
from botocore.exceptions import ClientError

from .cognito_auth import CognitoAuthenticator, AuthSession, cognito_config_from_env, require_auth
from .aws_storage import get_storage, get_evidence_store, MatchStateConflict
from .models import BattingStyle, Player, RoleType
from .provenance import unverified_provenance
from .wt20_registry import get_wt20_registry
from .s3_warehouse import get_s3_warehouse
from .matchup_intelligence import MatchupIntelligenceEngine
from .ortools_optimizer import ORToolsCricketOptimizer
from .player_battles_mcp import PlayerBattlesMCPEngine

router = APIRouter(prefix="/api/v1/match", tags=["match-workflow"])

_MATCH_LIFECYCLE = [
    "DISCOVERED",
    "PLAYER_POOL_AVAILABLE",
    "PRE_MATCH_ANALYSIS",
    "TOSS_PENDING",
    "TOSS_RECORDED",
    "XI_CONFIRMED",
    "FINAL_ANALYSIS",
    "TEAM_GENERATED",
    "LIVE",
    "COMPLETED",
]


def _save_state(match_id: str, user_sub: str, state: dict, payload: dict) -> None:
    """Save a lifecycle transition without overwriting a newer stored revision."""
    store = get_storage()
    creating = not state and payload.get("registered_by") is not None
    try:
        if creating:
            store.save_match_state(match_id, user_sub, payload["lifecycle_state"], payload)
        elif "revision" in state:
            store.save_match_state(
                match_id,
                user_sub,
                payload.get("lifecycle_state", state.get("lifecycle_state", "DISCOVERED")),
                payload,
                expected_revision=state["revision"],
            )
        else:
            # Upgrade revision-less records once, then use normal revision checks.
            store.save_match_state(
                match_id,
                user_sub,
                payload.get("lifecycle_state", state.get("lifecycle_state", "DISCOVERED")),
                payload,
                expected_revision=0,
            )
    except MatchStateConflict as exc:
        raise HTTPException(409, "Match state changed; reload and retry") from exc
    except ClientError as exc:
        if exc.response.get("Error", {}).get("Code") == "ConditionalCheckFailedException":
            raise HTTPException(409, "Match state changed; reload and retry") from exc
        raise HTTPException(503, "Match storage unavailable") from exc
    except Exception as exc:
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(503, "Match storage unavailable") from exc


def _authenticator() -> CognitoAuthenticator:
    return CognitoAuthenticator(cognito_config_from_env())


class MatchRegisterRequest(BaseModel):
    match_id: str = Field(min_length=1, max_length=128)
    competition: str = Field(min_length=1)
    format: str = Field(min_length=1)
    match_date: str  # ISO date
    home_team: str = Field(min_length=1)
    away_team: str = Field(min_length=1)
    venue: str = Field(min_length=1)
    venue_city: Optional[str] = None
    source: str = "operator_registered"
    observation_timestamp: Optional[str] = None


class PlayerPoolEntry(BaseModel):
    id: str
    name: str
    team: str
    role: RoleType
    credits: float = Field(gt=0, le=20, multiple_of=0.1)
    batting_style: BattingStyle
    bowling_style: Optional[str] = None
    batting_order_projected: int
    expected_overs: float = 0.0
    projected_ownership: Optional[float] = Field(default=None, ge=0, le=100)
    captain_percentage: Optional[float] = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    vice_captain_percentage: Optional[float] = Field(default=None, ge=0, le=100, allow_inf_nan=False)
    projected_points: Optional[float] = Field(default=None, allow_inf_nan=False)


class PlayerPoolRequest(BaseModel):
    match_id: str
    players: list[PlayerPoolEntry]
    fantasy_credits: float = Field(gt=0, allow_inf_nan=False)
    source: str = "operator_entry"
    observation_timestamp: Optional[str] = None


class TossRecordRequest(BaseModel):
    match_id: str
    toss_winner: str
    toss_decision: str  # "bat" or "bowl"
    statement: Optional[str] = None


class XIConfirmRequest(BaseModel):
    match_id: str
    home_xi: list[str]  # exactly 11 player ids
    away_xi: list[str]  # exactly 11 player ids


@router.post("/register")
def register_match(
    request: MatchRegisterRequest,
    session: AuthSession = Depends(require_auth),
):
    """Register a new fixture and initialise its lifecycle at DISCOVERED."""
    try:
        existing = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if request.home_team.strip().casefold() == request.away_team.strip().casefold():
        raise HTTPException(422, 'Teams must be distinct')
    if existing:
        raise HTTPException(status_code=409, detail="Match id already registered for this user")
    try:
        datetime.fromisoformat(request.match_date)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="match_date must be ISO 8601") from exc

    payload = {
        "match_id": request.match_id,
        "competition": request.competition,
        "format": request.format,
        "match_date": request.match_date,
        "home_team": request.home_team,
        "away_team": request.away_team,
        "venue": request.venue,
        "venue_city": request.venue_city,
        "source": request.source,
        "observation_timestamp": request.observation_timestamp
        or datetime.now(timezone.utc).isoformat(),
        "registered_by": session.user_sub,
        "lifecycle_state": "DISCOVERED",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "data_provenance": unverified_provenance().model_dump(mode="json"),
    }
    _save_state(request.match_id, session.user_sub, existing or {}, payload)
    return {
        "status": "registered",
        "match_id": request.match_id,
        "lifecycle_state": "DISCOVERED",
    }


@router.post("/player-pool")
def register_player_pool(
    request: PlayerPoolRequest,
    session: AuthSession = Depends(require_auth),
):
    """Register the actual player pool for a match with credits and roles.

    Never invents player IDs, credits or ownership values. Ownership percentages
    must be supplied by the operator or left unavailable.
    """
    try:
        state = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered; register the fixture first")
    if state.get("lifecycle_state") not in {"DISCOVERED", "PLAYER_POOL_AVAILABLE"}:
        raise HTTPException(status_code=409, detail="Player pool already locked for this match")

    payload = state["payload"]
    ids = {p.id for p in request.players}
    if len(ids) != len(request.players) or any(not pid.strip() for pid in ids):
        raise HTTPException(422, "Player IDs must be unique and nonempty")
    if any(p.team not in {payload["home_team"], payload["away_team"]} for p in request.players):
        raise HTTPException(422, "Player pool contains a team outside the registered fixture")
    for side in ("home_team", "away_team"):
        if sum(p.team == payload[side] for p in request.players) < 11:
            raise HTTPException(422, "Each registered team needs at least 11 players")
    prov = unverified_provenance().model_dump(mode="json")
    players = []
    for entry in request.players:
        players.append(
            {
                "id": entry.id,
                "name": entry.name,
                "team": entry.team,
                "role": entry.role,
                "credits": entry.credits,
                "batting_style": entry.batting_style,
                "bowling_style": entry.bowling_style,
                "batting_order": entry.batting_order_projected,
                "batting_order_projected": entry.batting_order_projected,
                "expected_overs": entry.expected_overs,
                "is_confirmed_xi": False,
                "projected_ownership": entry.projected_ownership,
                "ownership_available": entry.projected_ownership is not None,
                "projected_points": entry.projected_points,
                "ceiling_score": 0.0,
                "floor_score": 0.0,
                "captain_percentage": entry.captain_percentage,
                "vice_captain_percentage": entry.vice_captain_percentage,
                "differential_tag": None,
                "provenance": prov,
            }
        )

    payload = dict(state.get("payload", {}))
    payload.update(
        {
            "fantasy_credits": request.fantasy_credits,
            "player_count": len(players),
            "players": players,
            "source": request.source,
            "observation_timestamp": request.observation_timestamp
            or datetime.now(timezone.utc).isoformat(),
            "player_pool_registered_by": session.user_sub,
            "lifecycle_state": "PLAYER_POOL_AVAILABLE",
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
    )
    _save_state(request.match_id, session.user_sub, state, payload)
    return {
        "status": "player_pool_registered",
        "match_id": request.match_id,
        "player_count": len(players),
        "fantasy_credits": request.fantasy_credits,
        "lifecycle_state": "PLAYER_POOL_AVAILABLE",
    }


@router.post("/toss")
def record_toss(
    request: TossRecordRequest,
    session: AuthSession = Depends(require_auth),
):
    """Record the attested toss winner and decision for a connected fixture.

    User-attested evidence; marked as such, not provider-verified.
    """
    try:
        state = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")
    if state.get("lifecycle_state") not in {
        "PLAYER_POOL_AVAILABLE",
        "PRE_MATCH_ANALYSIS",
        "TOSS_PENDING",
    }:
        raise HTTPException(
            status_code=409, detail="Toss can only be recorded after player pool registration"
        )

    decision = request.toss_decision.lower()
    if decision not in {"bat", "bowl"}:
        raise HTTPException(status_code=422, detail="toss_decision must be 'bat' or 'bowl'")

    payload = dict(state.get("payload", {}))
    if request.toss_winner not in (payload["home_team"], payload["away_team"]):
        raise HTTPException(422, "Toss winner must be a registered team")
    payload["toss"] = {
        "winner": request.toss_winner,
        "decision": decision,
        "statement": request.statement,
        "recorded_by": session.user_sub,
        "recorded_at": datetime.now(timezone.utc).isoformat(),
        "evidence_type": "USER_ATTESTED_NOT_PROVIDER_VERIFIED",
    }
    payload["lifecycle_state"] = "TOSS_RECORDED"
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()

    _save_state(request.match_id, session.user_sub, state, payload)
    return {
        "status": "toss_recorded",
        "match_id": request.match_id,
        "toss_winner": request.toss_winner,
        "toss_decision": decision,
        "evidence_type": "USER_ATTESTED_NOT_PROVIDER_VERIFIED",
        "lifecycle_state": "TOSS_RECORDED",
    }


def _validate_xi(payload, home, away):
    players = payload["players"]
    teams = {p["id"]: p["team"] for p in players}
    if len(teams) != len(players) or len(home) != 11 or len(away) != 11 or len(set(home + away)) != 22:
        raise HTTPException(422, "Two distinct XIs of 11 unique players are required")
    if payload["home_team"] == payload["away_team"]:
        raise HTTPException(422, "Teams must differ")
    for xi, side in ((home, "home_team"), (away, "away_team")):
        if any(not pid.strip() or teams.get(pid) != payload[side] for pid in xi):
            raise HTTPException(422, "XI player does not belong to the registered side")
    return set(home + away)


def confirmed_roster(state, match_id, user_sub):
    """Revalidate persisted evidence, including records written by older deployments."""
    payload = state["payload"]
    stage = state["lifecycle_state"]
    xi = payload.get("confirmed_xi") or {}
    toss = payload.get("toss") or {}
    if (stage not in {"XI_CONFIRMED", "FINAL_ANALYSIS", "TEAM_GENERATED"}
            or payload.get("lifecycle_state") != stage
            or state.get("match_id") != match_id or payload.get("match_id") != match_id
            or state.get("user_sub") != user_sub or xi.get("confirmed_by") != user_sub
            or toss.get("recorded_by") != user_sub or toss.get("decision") not in {"bat", "bowl"}
            or toss.get("winner") not in (payload.get("home_team"), payload.get("away_team"))):
        raise HTTPException(409, "A confirmed XI and toss for this match and user are required")
    ids = _validate_xi(payload, xi.get("home", []), xi.get("away", []))
    return [p for p in payload["players"] if p["id"] in ids]


@router.post("/xi/confirm")
def confirm_xi(
    request: XIConfirmRequest,
    session: AuthSession = Depends(require_auth),
):
    """Confirm the 22-player starting XI and lock unconfirmed players out of eligibility.

    Requires exactly 11 players per team drawn from the registered pool.
    """
    try:
        state = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")
    if state.get("lifecycle_state") != "TOSS_RECORDED":
        raise HTTPException(status_code=409, detail="XI can only be confirmed after the toss is recorded")

    # Store private match evidence directly. The global custom-fixture engine
    # accepts only custom_* identifiers and reassigns player IDs by name.
    payload = dict(state["payload"])
    all_xi = _validate_xi(payload, request.home_xi, request.away_xi)
    known_ids = {p["id"] for p in payload["players"]}
    payload["players"] = [dict(p, is_confirmed_xi=p["id"] in all_xi) for p in payload["players"]]
    payload["confirmed_xi"] = {
        "home": request.home_xi,
        "away": request.away_xi,
        "confirmed_by": session.user_sub,
        "confirmed_at": datetime.now(timezone.utc).isoformat(),
        "evidence_type": "USER_ATTESTED_CONFIRMED_XI",
    }
    payload["unconfirmed_players_excluded"] = sorted(known_ids - all_xi)
    payload["lifecycle_state"] = "XI_CONFIRMED"
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()

    _save_state(request.match_id, session.user_sub, state, payload)
    return {
        "status": "xi_confirmed",
        "match_id": request.match_id,
        "home_xi_count": len(request.home_xi),
        "away_xi_count": len(request.away_xi),
        "unconfirmed_players_excluded": len(payload["unconfirmed_players_excluded"]),
        "lifecycle_state": "XI_CONFIRMED",
        "intelligence_available": bool(payload.get("matchup_data")),
    }


@router.get("/player-intelligence/{match_id}/{player_id}")
def player_intelligence(
    match_id: str,
    player_id: str,
    session: AuthSession = Depends(require_auth),
):
    """Retrieve computed historical evidence for a player within a match context.

    Separates observed facts (from DuckDB archive) from model estimates.
    Missing evidence is reported as unavailable; nothing is fabricated.
    """
    try:
        state = get_storage().get_match_state(match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    registry = get_wt20_registry()
    try:
        splits = registry.get_player_split_windows(player_id)
    except Exception:
        splits = {"status": "unavailable", "reason": "No historical records for this player id"}

    players = state.get("payload", {}).get("players", [])
    pool_player = next((p for p in players if p.get("id") == player_id), None)

    observed = {
        "player_id": player_id,
        "name": pool_player.get("name") if pool_player else None,
        "team": pool_player.get("team") if pool_player else None,
        "role": pool_player.get("role") if pool_player else None,
        "credits": pool_player.get("credits") if pool_player else None,
        "historical_splits": splits,
        "sample_sizes": splits.get("sample_sizes") if isinstance(splits, dict) else None,
        "evidence_status": (
            "AVAILABLE" if splits and splits.get("status") != "unavailable" else "UNAVAILABLE"
        ),
        "data_provenance": unverified_provenance().model_dump(mode="json"),
    }

    estimates = {
        "projected_points": pool_player.get("projected_points") if pool_player else None,
        "ceiling_score": pool_player.get("ceiling_score") if pool_player else None,
        "floor_score": pool_player.get("floor_score") if pool_player else None,
        "expected_batting_opportunities": pool_player.get("batting_order_projected") if pool_player else None,
        "bowling_workload_overs": pool_player.get("expected_overs") if pool_player else None,
        "estimation_status": "MODEL_ESTIMATE_UNCALIBRATED",
        "notes": "These are model estimates, not observed historical facts. Calibration against actual contest outcomes is not established.",
    }

    return {
        "match_id": match_id,
        "observed": observed,
        "estimates": estimates,
        "separation": "observed facts come from the Cricsheet DuckDB archive; estimates are uncalibrated model outputs.",
    }


@router.get("/lifecycle/{match_id}")
def get_lifecycle(
    match_id: str,
    session: AuthSession = Depends(require_auth),
):
    try:
        state = get_storage().get_match_state(match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")
    payload = state.get("payload", {})
    return {
        "match_id": match_id,
        "lifecycle_state": state.get("lifecycle_state", "DISCOVERED"),
        "toss": payload.get("toss"),
        "confirmed_xi": payload.get("confirmed_xi"),
        "player_count": payload.get("player_count"),
        "fantasy_credits": payload.get("fantasy_credits"),
        "data_provenance": payload.get("data_provenance"),
    }


# =========================================================================
# Matchup data registration (operator-supplied H2H battle records)
# =========================================================================

class MatchupRecord(BaseModel):
    batter: str = Field(min_length=1)
    bowler: str = Field(min_length=1)
    balls: int = Field(ge=0)
    runs: int = Field(ge=0)
    dismissals: int = Field(ge=0)
    dots: int = Field(ge=0)
    fours: int = Field(ge=0)
    sixes: int = Field(ge=0)
    bowling_style: str = Field(default="Unknown")


class MatchupDataRequest(BaseModel):
    match_id: str = Field(min_length=1)
    matchups: list[MatchupRecord]
    source: str = Field(default="operator_supplied")


@router.post("/matchup-data")
def register_matchup_data(
    request: MatchupDataRequest,
    session: AuthSession = Depends(require_auth),
):
    """Register operator-supplied head-to-head batter-vs-bowler battle records.

    These feed the matchup intelligence engine and GL optimizer. No data is
    fabricated; only supplied records are stored.
    """
    try:
        state = get_storage().get_match_state(request.match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    # Validate matchup records
    for m in request.matchups:
        if m.dismissals > m.balls:
            raise HTTPException(status_code=422, detail=f"Dismissals exceed balls for {m.batter} vs {m.bowler}")
        if m.dots > m.balls:
            raise HTTPException(status_code=422, detail=f"Dot balls exceed balls for {m.batter} vs {m.bowler}")

    payload = dict(state.get("payload", {}))
    existing = payload.get("matchup_data", [])
    existing.extend([m.model_dump() for m in request.matchups])
    payload["matchup_data"] = existing
    payload["matchup_data_source"] = request.source
    payload["matchup_data_registered_at"] = datetime.now(timezone.utc).isoformat()
    payload["matchup_data_registered_by"] = session.user_sub

    _save_state(request.match_id, session.user_sub, state, payload)

    # Also persist to S3 warehouse as raw intelligence evidence
    try:
        warehouse = get_s3_warehouse()
        comp = state.get("payload", {}).get("competition", "unknown")
        match_date = state.get("payload", {}).get("match_date", "unknown")
        year = match_date[:4] if match_date else "unknown"
        warehouse.put_intelligence(
            "player-battles",
            comp,
            request.match_id,
            f"{session.user_sub}/matchup_data.json",
            {
                "match_id": request.match_id,
                "source": request.source,
                "registered_by": session.user_sub,
                "registered_at": datetime.now(timezone.utc).isoformat(),
                "matchups": [m.model_dump() for m in request.matchups],
                "data_provenance": unverified_provenance().model_dump(mode="json"),
            },
        )
    except Exception:
        logging.exception("Matchups saved in DynamoDB but warehouse copy failed")

    return {
        "status": "matchup_data_registered",
        "match_id": request.match_id,
        "matchups_stored": len(request.matchups),
        "source": request.source,
    }


# =========================================================================
# Pre-match research (before toss)
# =========================================================================

class PreMatchResearchResponse(BaseModel):
    match_id: str
    lifecycle_state: str
    home_team: str
    away_team: str
    format: str
    venue: str
    toss_recorded: bool
    xi_confirmed: bool
    player_pool_size: int
    matchup_records_available: int
    matchup_intelligence: dict[str, Any]
    player_intelligence: list[dict[str, Any]]
    data_provenance: dict[str, Any]
    research_timestamp: str


@router.get("/pre-match-research/{match_id}", response_model=PreMatchResearchResponse)
def pre_match_research(
    match_id: str,
    session: AuthSession = Depends(require_auth),
):
    """Generate pre-match research intelligence before the toss.

    Uses registered player pool and any supplied H2H matchup data.
    Does NOT require confirmed XI or toss. Marked as pre-toss estimates.
    """
    try:
        state = get_storage().get_match_state(match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    payload = state.get("payload", {})
    players = payload.get("players", [])
    matchup_data = payload.get("matchup_data", [])

    # Build matchup intelligence from supplied data
    custom_engine = MatchupIntelligenceEngine(
        PlayerBattlesMCPEngine(matchups_db=matchup_data)
    )

    # Compute matchup intelligence for cross-team pairs
    home_team = payload.get("home_team", "Home")
    away_team = payload.get("away_team", "Away")
    match_format = payload.get("format", "T20")
    venue = payload.get("venue", "Unknown")

    # Convert stored player dicts to Player objects for matchup engine
    player_objs = [Player(**dict(p, projected_points=p.get("projected_points") or 0.0)) for p in players]

    matchup_intel = custom_engine.compute_matchup_intelligence(
        player_objs, home_team, away_team, source="operator_supplied_matchups"
    )

    # Player intelligence summaries
    player_summaries = []
    for p in player_objs:
        summary = custom_engine.batter_matchup_summary(matchup_intel, p.id) if p.role in ("BAT", "WK", "AR") else None
        bowler_summary = custom_engine.bowler_matchup_summary(matchup_intel, p.id) if p.role == "BOWL" else None
        player_summaries.append({
            "player_id": p.id,
            "name": p.name,
            "team": p.team,
            "role": p.role,
            "credits": p.credits,
            "projected_ownership": p.projected_ownership if p.ownership_available else None,
            "ownership_available": p.ownership_available,
            "captain_percentage": p.captain_percentage,
            "vice_captain_percentage": p.vice_captain_percentage,
            "batter_matchup": summary if p.role in ("BAT", "WK", "AR") else None,
            "bowler_matchup": bowler_summary if p.role == "BOWL" else None,
        })

    # Persist pre-match research to S3 warehouse
    try:
        warehouse = get_s3_warehouse()
        match_date = payload.get("match_date", "unknown")
        year = match_date[:4] if match_date else "unknown"
        warehouse.put_intelligence(
            "pre-match",
            payload.get("competition", "unknown"),
            match_id,
            f"{session.user_sub}/pre_match_research.json",
            {
                "match_id": match_id,
                "home_team": home_team,
                "away_team": away_team,
                "format": match_format,
                "venue": venue,
                "toss_recorded": bool(payload.get("toss")),
                "xi_confirmed": bool(payload.get("confirmed_xi")),
                "matchup_intelligence": matchup_intel.data_provenance,
                "player_intelligence": player_summaries,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "data_provenance": unverified_provenance().model_dump(mode="json"),
            },
        )
    except Exception:
        logging.exception("Could not archive match analysis")

    return {
        "match_id": match_id,
        "lifecycle_state": state.get("lifecycle_state", "DISCOVERED"),
        "home_team": home_team,
        "away_team": away_team,
        "format": match_format,
        "venue": venue,
        "toss_recorded": bool(payload.get("toss")),
        "xi_confirmed": bool(payload.get("confirmed_xi")),
        "player_pool_size": len(players),
        "matchup_records_available": len(matchup_data),
        "matchup_intelligence": matchup_intel.data_provenance,
        "player_intelligence": player_summaries,
        "data_provenance": unverified_provenance().model_dump(mode="json"),
        "research_timestamp": datetime.now(timezone.utc).isoformat(),
    }


# =========================================================================
# Post-toss recalculation (after toss + XI confirmed)
# =========================================================================

class PostTossRecalcResponse(BaseModel):
    match_id: str
    toss_winner: Optional[str]
    toss_decision: Optional[str]
    xi_confirmed: bool
    recalculated_at: str
    matchup_intelligence: dict[str, Any]
    player_intelligence: list[dict[str, Any]]
    data_provenance: dict[str, Any]


@router.post("/post-toss-recalc/{match_id}", response_model=PostTossRecalcResponse)
def post_toss_recalculation(
    match_id: str,
    session: AuthSession = Depends(require_auth),
):
    """Recalculate match intelligence after toss and confirmed XI.

    Removes unconfirmed players, recalculates batting positions, bowling
    opportunities, and individual matchups based on the confirmed 22-player pool.
    """
    try:
        state = get_storage().get_match_state(match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    payload = state.get("payload", {})
    toss = payload.get("toss")
    confirmed_players = confirmed_roster(state, match_id, session.user_sub)
    unconfirmed = payload.get("unconfirmed_players_excluded", [])

    home_team = payload.get("home_team", "Home")
    away_team = payload.get("away_team", "Away")
    match_format = payload.get("format", "T20")
    venue = payload.get("venue", "Unknown")

    # Build matchup intelligence from supplied data + confirmed XI
    matchup_data = payload.get("matchup_data", [])
    custom_engine = MatchupIntelligenceEngine(
        PlayerBattlesMCPEngine(matchups_db=matchup_data)
    )

    player_objs = [Player(**dict(p, projected_points=p.get("projected_points") or 0.0)) for p in confirmed_players]

    matchup_intel = custom_engine.compute_matchup_intelligence(
        player_objs, home_team, away_team, source="post_toss_confirmed_xi"
    )

    # Player intelligence summaries
    player_summaries = []
    for p in player_objs:
        summary = custom_engine.batter_matchup_summary(matchup_intel, p.id) if p.role in ("BAT", "WK", "AR") else None
        bowler_summary = custom_engine.bowler_matchup_summary(matchup_intel, p.id) if p.role == "BOWL" else None
        player_summaries.append({
            "player_id": p.id,
            "name": p.name,
            "team": p.team,
            "role": p.role,
            "credits": p.credits,
            "projected_ownership": p.projected_ownership if p.ownership_available else None,
            "ownership_available": p.ownership_available,
            "captain_percentage": p.captain_percentage,
            "vice_captain_percentage": p.vice_captain_percentage,
            "batter_matchup": summary if p.role in ("BAT", "WK", "AR") else None,
            "bowler_matchup": bowler_summary if p.role == "BOWL" else None,
        })

    # Persist post-toss recalculation to S3 warehouse
    try:
        warehouse = get_s3_warehouse()
        match_date = payload.get("match_date", "unknown")
        year = match_date[:4] if match_date else "unknown"
        warehouse.put_intelligence(
            "post-toss",
            payload.get("competition", "unknown"),
            match_id,
            f"{session.user_sub}/post_toss_recalc.json",
            {
                "match_id": match_id,
                "toss_winner": toss.get("winner"),
                "toss_decision": toss.get("decision"),
                "xi_confirmed": True,
                "confirmed_player_count": len(confirmed_players),
                "unconfirmed_players_excluded": unconfirmed,
                "matchup_intelligence": matchup_intel.data_provenance,
                "player_intelligence": player_summaries,
                "recalculated_at": datetime.now(timezone.utc).isoformat(),
                "data_provenance": unverified_provenance().model_dump(mode="json"),
            },
        )
    except Exception:
        logging.exception("Could not archive match analysis")

    return {
        "match_id": match_id,
        "toss_winner": toss.get("winner"),
        "toss_decision": toss.get("decision"),
        "xi_confirmed": True,
        "recalculated_at": datetime.now(timezone.utc).isoformat(),
        "matchup_intelligence": matchup_intel.data_provenance,
        "player_intelligence": player_summaries,
        "data_provenance": unverified_provenance().model_dump(mode="json"),
    }


# =========================================================================
# GL optimization (one best GL team using matchup intelligence)
# =========================================================================

class GLOptimizeRequest(BaseModel):
    match_id: str = Field(min_length=1)
    num_lineups: int = Field(default=1, ge=1, le=5)
    credit_cap: float = Field(default=100.0, ge=0)
    objective: str = Field(default="upper_tail")


@router.post("/gl/optimize/{match_id}")
def gl_optimize(
    match_id: str,
    request: GLOptimizeRequest,
    session: AuthSession = Depends(require_auth),
):
    """Generate one best GL team using matchup intelligence and CP-SAT optimization.

    Requires confirmed XI. Uses batter-vs-bowler H2H advantage as an additive
    objective term alongside projected points. No ownership percentages are
    fabricated; only supplied values are used.
    """
    try:
        state = get_storage().get_match_state(match_id, session.user_sub)
    except Exception as exc:
        raise HTTPException(503, 'Match storage unavailable') from exc
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")

    payload = state.get("payload", {})
    if request.match_id != match_id:
        raise HTTPException(422, "Path and request match IDs must agree")
    confirmed_players = confirmed_roster(state, match_id, session.user_sub)
    home_team, away_team = payload["home_team"], payload["away_team"]
    cap = min(request.credit_cap, payload["fantasy_credits"])

    # Build matchup intelligence
    matchup_data = payload.get("matchup_data", [])
    custom_engine = MatchupIntelligenceEngine(
        PlayerBattlesMCPEngine(matchups_db=matchup_data)
    )

    if any(p.get("projected_points") is None for p in confirmed_players):
        raise HTTPException(409, "Supply projections for every confirmed player")
    player_objs = [Player(**p) for p in confirmed_players]

    matchup_intel = custom_engine.compute_matchup_intelligence(
        player_objs, home_team, away_team, source="gl_optimization"
    )

    # Run GL optimization with matchup intelligence
    optimizer = ORToolsCricketOptimizer(player_objs)
    lineups = optimizer.generate_grand_league_portfolio(
        num_teams=request.num_lineups, min_credits=0, max_credits=cap,
        matchup_intelligence=matchup_intel,
    )

    if not lineups:
        raise HTTPException(status_code=503, detail="GL optimizer could not generate a valid lineup")

    # Rank the full portfolio by projected points; rank 1 is the headline
    # team for backward compatibility, but ALL requested lineups are returned
    # (previously lineups[1:] were silently discarded). Ranking is our model
    # order, not a calibrated contest rank.
    ranked = sorted(lineups, key=lambda l: l.projected_points, reverse=True)
    best = ranked[0]

    def _selected(lineup):
        rows = []
        for p in lineup.players:
            p_matchup = custom_engine.batter_matchup_summary(matchup_intel, p.id) if p.role in ("BAT", "WK", "AR") else None
            rows.append({
                "player_id": p.id,
                "name": p.name,
                "team": p.team,
                "role": p.role,
                "credits": p.credits,
                "projected_points": p.projected_points,
                "projected_ownership": p.projected_ownership if p.ownership_available else None,
                "is_captain": p.id == lineup.captain.id,
                "is_vice_captain": p.id == lineup.vice_captain.id,
                "batter_matchup": p_matchup,
            })
        return rows

    selected_players = _selected(best)

    def _lineup_entry(rank, lineup):
        return {
            "rank": rank,
            "total_credits": lineup.total_credits,
            "projected_points": lineup.projected_points,
            "captain": lineup.captain.name,
            "vice_captain": lineup.vice_captain.name,
            "composition": {role: sum(p.role == role for p in lineup.players) for role in ("WK", "BAT", "AR", "BOWL")},
            "team_balance": lineup.team_balance,
            "matchup_insights": lineup.matchup_insights,
            "selected_players": _selected(lineup),
        }

    result = {
        "match_id": match_id,
        "contest_id": f"GL_{match_id}",
        "credit_cap": cap,
        "objective": request.objective,
        "total_credits": best.total_credits,
        "projected_points": best.projected_points,
        "captain": best.captain.name,
        "vice_captain": best.vice_captain.name,
        "composition": {role: sum(p.role == role for p in best.players) for role in ("WK", "BAT", "AR", "BOWL")},
        "team_balance": best.team_balance,
        "matchup_insights": best.matchup_insights,
        "selected_players": selected_players,
        "teams_generated": len(ranked),
        "ranking_basis": "projected_points_desc",
        "rank_one_claim": None,
        "lineups": [_lineup_entry(i, l) for i, l in enumerate(ranked, start=1)],
        "data_provenance": unverified_provenance().model_dump(mode="json"),
        "optimized_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        get_s3_warehouse().put_optimization(
            "gl", payload["competition"], match_id, f"{session.user_sub}/gl_lineup.json", result,
        )
    except Exception as exc:
        raise HTTPException(503, "Could not persist optimized lineup") from exc
    return result
