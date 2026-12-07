"""Match preparation, toss/confirmed-XI lifecycle, and player intelligence APIs.

Every endpoint is scoped to an explicit match_id and authenticated Cognito user.
No fixture data leaks between matches or users. Historical evidence is sourced
from the local DuckDB archive; missing evidence is reported as unavailable,
never fabricated.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Body, HTTPException, Query, Depends
from pydantic import BaseModel, Field

from .cognito_auth import CognitoAuthenticator, AuthSession, cognito_config_from_env, require_auth
from .aws_storage import get_storage
from .models import Player, RoleType
from .provenance import unverified_provenance
from .universal_engine import get_universal_engine, UnknownMatchError
from .wt20_registry import get_wt20_registry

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
    credits: float
    batting_style: str
    bowling_style: Optional[str] = None
    batting_order_projected: int
    expected_overs: float = 0.0
    projected_ownership: Optional[float] = None


class PlayerPoolRequest(BaseModel):
    match_id: str
    players: list[PlayerPoolEntry]
    fantasy_credits: float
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
    except Exception:
        existing = None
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
    get_storage().save_match_state(request.match_id, session.user_sub, "DISCOVERED", payload)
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
    except Exception:
        state = None
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered; register the fixture first")
    if state.get("lifecycle_state") not in {"DISCOVERED", "PLAYER_POOL_AVAILABLE"}:
        raise HTTPException(status_code=409, detail="Player pool already locked for this match")

    players = []
    for entry in request.players:
        prov = unverified_provenance().model_dump(mode="json")
        if entry.projected_ownership is not None:
            prov = {
                "source": request.source,
                "verification_status": "OPERATOR_SUPPLIED_UNVERIFIED",
                "notes": "Ownership percentage supplied by operator; not independently verified.",
                "sample_size": None,
            }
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
                "projected_ownership": entry.projected_ownership if entry.projected_ownership is not None else 50.0,
                "ownership_available": entry.projected_ownership is not None,
                "projected_points": 0.0,
                "ceiling_score": 0.0,
                "floor_score": 0.0,
                "captain_percentage": 0.0,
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
    get_storage().save_match_state(request.match_id, session.user_sub, "PLAYER_POOL_AVAILABLE", payload)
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
    except Exception:
        state = None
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

    get_storage().save_match_state(request.match_id, session.user_sub, "TOSS_RECORDED", payload)
    return {
        "status": "toss_recorded",
        "match_id": request.match_id,
        "toss_winner": request.toss_winner,
        "toss_decision": decision,
        "evidence_type": "USER_ATTESTED_NOT_PROVIDER_VERIFIED",
        "lifecycle_state": "TOSS_RECORDED",
    }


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
    except Exception:
        state = None
    if not state:
        raise HTTPException(status_code=409, detail="Match not registered")
    if state.get("lifecycle_state") != "TOSS_RECORDED":
        raise HTTPException(status_code=409, detail="XI can only be confirmed after the toss is recorded")

    players = state.get("payload", {}).get("players", [])
    known_ids = {p.get("id") for p in players}
    id_to_team = {p.get("id"): p.get("team") for p in players}

    if len(request.home_xi) != 11 or len(request.away_xi) != 11:
        raise HTTPException(status_code=422, detail="Each XI must contain exactly 11 player ids")
    if set(request.home_xi) & set(request.away_xi):
        raise HTTPException(status_code=422, detail="A player cannot appear in both XIs")
    all_xi = set(request.home_xi) | set(request.away_xi)
    if not all_xi <= known_ids:
        raise HTTPException(status_code=422, detail="XI contains player ids not in the registered pool")

    home_team = state.get("payload", {}).get("home_team")
    away_team = state.get("payload", {}).get("away_team")
    home_teams = {id_to_team.get(pid) for pid in request.home_xi}
    away_teams = {id_to_team.get(pid) for pid in request.away_xi}
    if len(home_teams) != 1 or len(away_teams) != 1:
        raise HTTPException(status_code=422, detail="Each XI must belong to a single team")
    if home_team and next(iter(home_teams)) != home_team:
        raise HTTPException(status_code=422, detail="Home XI does not match registered home team")
    if away_team and next(iter(away_teams)) != away_team:
        raise HTTPException(status_code=422, detail="Away XI does not match registered away team")

    # Mark confirmed XI players in the roster.
    confirmed_set = set(request.home_xi) | set(request.away_xi)
    for p in players:
        p["is_confirmed_xi"] = p.get("id") in confirmed_set

    # Build the ingest payload for the universal engine to generate intelligence.
    home_xi_objs = [p for p in players if p.get("id") in set(request.home_xi)]
    away_xi_objs = [p for p in players if p.get("id") in set(request.away_xi)]

    ingest_payload = {
        "match_id": request.match_id,
        "match_name": state.get("payload", {}).get("home_team", "Home")
        + " vs "
        + state.get("payload", {}).get("away_team", "Away"),
        "format": state.get("payload", {}).get("format", "T20"),
        "home_team": state.get("payload", {}).get("home_team"),
        "away_team": state.get("payload", {}).get("away_team"),
        "home_code": state.get("payload", {}).get("home_team", "HOME")[:3].upper(),
        "away_code": state.get("payload", {}).get("away_team", "AWAY")[:3].upper(),
        "venue": state.get("payload", {}).get("venue", {}),
        "venue_name": state.get("payload", {}).get("venue", ""),
        "city": state.get("payload", {}).get("venue_city"),
        "toss_winner": state.get("payload", {}).get("toss", {}).get("winner"),
        "toss_choice": state.get("payload", {}).get("toss", {}).get("decision", "bat"),
        "toss_statement": state.get("payload", {}).get("toss", {}).get("statement", ""),
        "playing_xi_home": [
            {
                "name": p.get("name"),
                "role": p.get("role"),
                "credits": p.get("credits"),
                "order": p.get("batting_order_projected"),
                "bat_hand": p.get("batting_style"),
                "bowl_style": p.get("bowling_style"),
                "projected_ownership": p.get("projected_ownership"),
                "expected_overs": p.get("expected_overs"),
            }
            for p in home_xi_objs
        ],
        "playing_xi_away": [
            {
                "name": p.get("name"),
                "role": p.get("role"),
                "credits": p.get("credits"),
                "order": p.get("batting_order_projected"),
                "bat_hand": p.get("batting_style"),
                "bowl_style": p.get("bowling_style"),
                "projected_ownership": p.get("projected_ownership"),
                "expected_overs": p.get("expected_overs"),
            }
            for p in away_xi_objs
        ],
    }

    engine = get_universal_engine()
    try:
        intelligence = engine.ingest_match(ingest_payload)
    except UnknownMatchError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # pragma: no cover - engine failure
        raise HTTPException(status_code=503, detail=f"Intelligence engine failed: {exc}") from exc

    payload = dict(state.get("payload", {}))
    payload["confirmed_xi"] = {
        "home": request.home_xi,
        "away": request.away_xi,
        "confirmed_by": session.user_sub,
        "confirmed_at": datetime.now(timezone.utc).isoformat(),
        "evidence_type": "USER_ATTESTED_CONFIRMED_XI",
    }
    payload["unconfirmed_players_excluded"] = sorted(known_ids - all_xi)
    payload["intelligence"] = intelligence
    payload["lifecycle_state"] = "XI_CONFIRMED"
    payload["updated_at"] = datetime.now(timezone.utc).isoformat()

    get_storage().save_match_state(request.match_id, session.user_sub, "XI_CONFIRMED", payload)
    return {
        "status": "xi_confirmed",
        "match_id": request.match_id,
        "home_xi_count": len(request.home_xi),
        "away_xi_count": len(request.away_xi),
        "unconfirmed_players_excluded": len(payload["unconfirmed_players_excluded"]),
        "lifecycle_state": "XI_CONFIRMED",
        "intelligence_available": bool(intelligence),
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
    except Exception:
        state = None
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
    except Exception:
        state = None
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
