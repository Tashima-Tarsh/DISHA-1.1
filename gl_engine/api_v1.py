"""Versioned, conservative API facade for the consolidated cricket workspace.

The three pre-existing engines remain available as libraries. This router
exposes a stable identity/roster/scoring/evaluation contract without silently
moving users across fixtures or promising calibrated predictions.
"""
from typing import Literal, Optional
from fastapi import APIRouter, HTTPException, Depends, Query
from pydantic import BaseModel, ConfigDict, Field

from .capabilities.c11_fantasy_scoring import CricketFantasyScoring
from .official_scoring import RULE_VERSION, SOURCE_URL, score_official
from .roster_safety import validate_roster
from .admin_auth import require_admin

router = APIRouter(prefix="/api/v1", tags=["stable-research-api"])


class ScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rule_version: Literal["legacy_v3", "dream11_published_2026_10_27", RULE_VERSION] = "legacy_v3"
    role: Literal["BAT", "WK", "AR", "BOWL"] = "BAT"
    was_dismissed: bool = False
    match_format: Literal["T20", "ODI", "T10"] = "T20"
    runs: int = Field(default=0, ge=0)
    fours: int = Field(default=0, ge=0)
    sixes: int = Field(default=0, ge=0)
    balls_faced: int = Field(default=0, ge=0)
    wickets: int = Field(default=0, ge=0)
    bowled_lbw: int = Field(default=0, ge=0)
    overs_bowled: float = Field(default=0, ge=0)
    runs_conceded: int = Field(default=0, ge=0)
    maidens: int = Field(default=0, ge=0)
    dots: int = Field(default=0, ge=0)
    catches: int = Field(default=0, ge=0)
    stumpings: int = Field(default=0, ge=0)
    run_outs_direct: int = Field(default=0, ge=0)
    run_outs_indirect: int = Field(default=0, ge=0)
    is_playing: bool = True
    is_womens: bool = False
    is_captain: bool = False
    is_vice_captain: bool = False


class OptimizeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture_id: str = Field(min_length=1, max_length=128)
    teams: int = Field(default=1, ge=1, le=5)
    max_overlap: int = Field(default=8, ge=0, le=11)


class EvidenceScoreRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    rule_version: Literal["dream11_t20_odi_reviewed_2026_12_06"]
    match_format: Literal["T20", "ODI"]
    role: Literal["BAT", "WK", "AR", "BOWL"]
    appearance: Literal["STARTING_XI", "ELIGIBLE_PLAYED_SUBSTITUTE", "NOT_ELIGIBLE"]
    stats: dict[str, int]
    dismissed: bool
    evidence_source: str = Field(min_length=1, max_length=1000)


@router.post("/score/evidence")
def score_observed_evidence(request: EvidenceScoreRequest):
    """One strict current-profile scoring implementation, shared with AWS."""
    from .evidence_scoring import score_evidence
    try:
        return score_evidence(**request.model_dump(exclude={"rule_version"}))
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@router.get("/evidence/matchup", dependencies=[Depends(require_admin)])
def dated_matchup_evidence(
    batter: str = Query(..., min_length=1, max_length=64),
    bowler: str = Query(..., min_length=1, max_length=64),
    before: str = Query(..., min_length=10, max_length=10),
    gender: Literal["male", "female"] = Query(...),
    format: Literal["T20", "IT20", "ODI", "ODM", "Test", "MDM"] = Query(...),
    competition: Optional[str] = Query(None, max_length=180),
):
    """Bridge to the existing IAM-backed, date-exclusive canonical evidence source."""
    from .aws_research_mcp import fetch
    try:
        return fetch("matchup-dated", batter=batter, bowler=bowler, before=before,
                     gender=gender, format=format, competition=competition)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(503, "Canonical historical evidence unavailable; no substitute data") from exc


@router.get("/readiness")
def research_readiness():
    """Measured local readiness, never an assertion of provider-verified XI or ROI."""
    import os
    from .universal_engine import get_universal_engine
    engine = get_universal_engine()
    return {
        "service": "RESEARCH_MODE",
        "available_connected_fixtures": len(engine.list_available_matches()),
        "playing_xi_verification": "MANUAL_ATTESTATION_ONLY",
        "data_mode": "OPEN_DATA_ONLY",
        "commercial_provider_required": False,
        "manual_ingestion_enabled": bool(os.getenv("CRICKET_ADMIN_TOKEN")),
        "official_fantasy_scoring_rule_version": RULE_VERSION,
        "model_calibrated_rank1_probabilities": False,
        "validated_real_world_profitability": False,
        "limitations": [
            "No licensed live-XI agreement guarantees",
            "No calibrated contest-field or Rank-1 distribution",
            "Request-time heavy work requires ingress quotas in production",
        ],
    }


@router.get("/engines")
def list_engines():
    return {
        "status": "RESEARCH_UNVERIFIED",
        "api_version": "v1",
        "primary": "gl_engine",
        "adapters": ["edgeforge"],
        "scoring": "gl_engine.capabilities.c11_fantasy_scoring",
        "scoring_rule_version": "legacy_v3",
        "live_provider_verification": "NOT_PROBED",
        "calibrated_contest_probabilities": False,
    }


@router.get("/fixtures")
def list_fixtures():
    from .universal_engine import get_universal_engine
    return {
        "fixtures": get_universal_engine().list_available_matches(),
        "verification_status": "UNVERIFIED",
    }


@router.get("/fixtures/{fixture_id}/roster")
def fixture_roster(fixture_id: str):
    from .universal_engine import get_universal_engine
    state = get_universal_engine().get_unified_state(fixture_id)
    players = state.get("players", [])
    validate_roster(players)
    return {
        "fixture_id": fixture_id,
        "players": players,
        "verification_status": state.get("match", {}).get(
            "data_provenance", "UNVERIFIED"
        ),
    }


@router.post("/score")
def score(request: ScoreRequest):
    data = request.model_dump(exclude={"rule_version"})
    if request.rule_version == RULE_VERSION:
        try:
            return {"rule_version": RULE_VERSION, "data": score_official(**data)}
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    data.pop("role")
    data.pop("was_dismissed")
    return {
        "rule_version": request.rule_version,
        "current_official_rule_verification": "LEGACY_ARCHIVAL_PROFILE",
        "data": CricketFantasyScoring().calculate_player_points(**data),
    }


class LiveXIRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture_id: str = Field(min_length=1, max_length=128)


@router.post("/live/verify-xi")
def verified_live_xi(request: LiveXIRequest, _admin: None = Depends(require_admin)):
    from .free_intake import get_match_state
    evidence = get_match_state(request.fixture_id)["xi_evidence"]
    return {"fixture_id": request.fixture_id, "status": evidence["agreement"]["status"] if evidence["agreement"] else "UNAVAILABLE",
            "xi_evidence": evidence, "live_xi_verified": False,
            "commercial_provider_required": False}


@router.get("/live/providers")
def live_provider_readiness():
    return {"data_mode": "OPEN_DATA_ONLY", "commercial_provider_required": False,
            "cricsheet": "HISTORICAL_ARCHIVE",
            "public_reference": "PUBLIC_RSS_REFERENCE_ONLY",
            "public_observations": "AUTHORIZED_INTAKE",
            "confirmed_xi": "PUBLIC_SOURCE_EVIDENCE_REQUIRED"}


from .free_intake import PublicScorecardObservation, public_scorecard_state


@router.post("/free/scorecard-observations")
def free_scorecard_observation(snapshot: PublicScorecardObservation, _admin: None = Depends(require_admin)):
    from .free_intake import save_snapshot
    return save_snapshot("scorecard", snapshot)


@router.get("/free/scorecards/{match_id}", dependencies=[Depends(require_admin)])
def free_scorecard(match_id: str):
    return public_scorecard_state(match_id)


@router.get("/scoring/rules")
def scoring_rules():
    return {
        "published_version": RULE_VERSION,
        "published_source": SOURCE_URL,
        "reviewed_on": "2026-12-03",
        "formats": ["T20", "ODI"],
        "t10_profile_status": "UNVERIFIED_LEGACY_RESEARCH_PROFILE",
        "legacy_profile_available": "legacy_v3",
        "selection_required": True,
        "caveat": "Published 2026 rules are not retroactive to historical contests.",
    }


@router.post("/optimize")
def optimize(request: OptimizeRequest):
    # Delegate to the existing validated CP-SAT route instead of creating
    # another independent solver or selecting an unrelated default fixture.
    from .web_app import get_ortools_lineups
    result = get_ortools_lineups(
        teams=request.teams,
        max_overlap=request.max_overlap,
        match_id=request.fixture_id,
    )
    return {
        "api_version": "v1",
        "fixture_id": request.fixture_id,
        "status": result.get("status", "UNAVAILABLE"),
        "lineups": result.get("lineups", []),
        "calibrated_contest_probabilities": False,
    }


@router.get("/ownership/estimation-status")
def ownership_estimation_status():
    from .ownership_leverage_model import OwnershipLeverageModel
    return OwnershipLeverageModel().estimation_metadata()


@router.get("/evaluation/model")
def out_of_time_model_evaluation():
    from .model_validation import audit_database
    return audit_database()


@router.get("/evaluation")
def evaluation():
    from .capabilities.c19_backtesting import CricketBacktesting
    return CricketBacktesting().execute()


# Free-only research intake: browser data and source-reported match observations
# are deliberately NOT a replacement for official XI verification.
from .free_intake import (
    BrowserPoolSnapshot, TossObservation, XIObservation,
    save_snapshot, get_match_state,
)


@router.post("/free/browser-pool")
def free_browser_pool(snapshot: BrowserPoolSnapshot, _admin: None = Depends(require_admin)):
    return save_snapshot("browser", snapshot)


@router.post("/free/toss-observations")
def free_toss_observation(snapshot: TossObservation, _admin: None = Depends(require_admin)):
    return save_snapshot("toss", snapshot)


@router.post("/free/xi-observations")
def free_xi_observation(snapshot: XIObservation, _admin: None = Depends(require_admin)):
    return save_snapshot("xi", snapshot)


@router.get("/free/matches/{match_id}")
def free_match_research(match_id: str, _admin: None = Depends(require_admin)):
    return get_match_state(match_id)


# WBBL-only historical records. Explicit cutoff prevents same-day lookahead.
from datetime import date
from .wbbl_historical import WBBLHistorical


@router.get("/free/wbbl-history/{player_name}")
def free_wbbl_history(player_name: str, before: date):
    return WBBLHistorical().player(player_name, before)


@router.get("/free/wbbl-matchup")
def free_wbbl_matchup(batter: str, bowler: str, before: date):
    return WBBLHistorical().matchup(batter, bowler, before)


# Canonical free WBBL fixture registration and conservative lineups.
from datetime import datetime, timezone
from .free_intake import (
    RegisteredFixture, register_fixture, get_registered_fixture, list_active_fixtures,
)
from .wbbl_fantasy import canonical_team, recommend as wbbl_recommend
from .free_reports import save_report, latest_report


@router.post("/free/fixtures")
def free_register_fixture(fixture: RegisteredFixture, _admin: None = Depends(require_admin)):
    return register_fixture(fixture)


@router.get("/free/watchlist")
def free_watchlist(_admin: None = Depends(require_admin)):
    return {"status": "USER_REGISTERED_UNVERIFIED", "matches": list_active_fixtures()}


def _generate_registered_report(match_id: str, teams: int, max_overlap: int) -> dict:
    if not 1 <= teams <= 5 or not 0 <= max_overlap <= 10:
        raise HTTPException(422, "Invalid team count or overlap")
    fixture = get_registered_fixture(match_id)
    if fixture is None:
        return {"status": "BLOCKED", "reason": "REGISTERED_FIXTURE_NOT_FOUND",
                "match_id": match_id, "lineups": []}
    if datetime.now(timezone.utc) >= datetime.fromisoformat(fixture["fantasy_lock_utc"]):
        return {"status": "BLOCKED", "reason": "FANTASY_LOCK_ALREADY_PASSED",
                "match_id": match_id, "lineups": []}
    state = get_match_state(match_id)
    reports = state["xi_evidence"].get("reports") or []
    if reports:
        announced = {canonical_team(reports[0]["team_a"]), canonical_team(reports[0]["team_b"])}
        registered = {canonical_team(fixture["team_a"]), canonical_team(fixture["team_b"])}
        if announced != registered:
            return {"status": "BLOCKED", "reason": "REGISTERED_TEAM_IDENTITY_MISMATCH",
                    "match_id": match_id, "lineups": []}
    target_date = datetime.fromisoformat(fixture["scheduled_start_utc"]).date()
    report = wbbl_recommend(match_id, target_date, teams, max_overlap)
    from .wbbl_weather import venue_forecast
    report["weather"] = venue_forecast(fixture)
    # The pitch can only be a source-reported observation. Forecast is separate.
    report["pitch_observation"] = {
        "status": "SOURCE_REPORTED_UNVERIFIED" if state.get("toss") and
                  state["toss"].get("pitch_report_text") else "NOT_AVAILABLE",
        "text": state["toss"].get("pitch_report_text") if state.get("toss") else None,
        "source": state["toss"].get("source_url") if state.get("toss") else None,
    }
    return report


@router.get("/free/matches/{match_id}/recommendations")
def free_recommendations(match_id: str, teams: int = 3, max_overlap: int = 8,
                         _admin: None = Depends(require_admin)):
    return _generate_registered_report(match_id, teams, max_overlap)


@router.post("/free/matches/{match_id}/generate")
def free_generate_and_store(match_id: str, teams: int = 3, max_overlap: int = 8,
                            _admin: None = Depends(require_admin)):
    report = _generate_registered_report(match_id, teams, max_overlap)
    stored = save_report(match_id, report)
    return {"report": report, "saved": stored}


@router.get("/free/matches/{match_id}/latest-report")
def free_latest_report(match_id: str, _admin: None = Depends(require_admin)):
    return latest_report(match_id)


@router.post("/free/wbbl/sync")
def free_sync_wbbl_archive(_admin: None = Depends(require_admin)):
    """Download open, attributed historical WBBL data; never live match facts."""
    from .wbbl_archive import sync_wbbl_archive
    try:
        return sync_wbbl_archive()
    except Exception as exc:
        # The previous successful archive remains usable.
        raise HTTPException(
            503, f"Cricsheet WBBL archive sync failed; last archive retained: {type(exc).__name__}"
        ) from exc
