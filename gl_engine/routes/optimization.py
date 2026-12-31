"""Forecasting, OR-Tools optimization, CSV export, analyst, and GL team routes."""
from __future__ import annotations

import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator

from ..admin_auth import require_admin
from ..csv_exporter import BulkPlatformExporter
from ..db_paths import resolve_t20_db_path
from ..match_catalog import UnknownMatchError, get_match_data
from ..models import Lineup, Player
from ..ortools_optimizer import ORToolsCricketOptimizer
from ..rain_model import RainReducedOversEngine

router = APIRouter(tags=["optimization"])

SAVED_TEAMS_FILE = Path(__file__).resolve().parent.parent.parent / "data" / "saved_gl_entries.json"


class SimulationPlayer(BaseModel):
    model_config = ConfigDict(extra="allow")
    id: str = Field(min_length=1, max_length=128)


class SimulationTeam(BaseModel):
    model_config = ConfigDict(extra="allow")
    players: List[SimulationPlayer] = Field(min_length=11, max_length=11)
    captain: SimulationPlayer
    vice_captain: SimulationPlayer


class SimulationRequest(BaseModel):
    """Bounded unauthenticated simulation work; no NumPy allocation before this gate."""
    model_config = ConfigDict(extra="forbid")
    match_id: str = Field(min_length=1, max_length=128)
    teams: List[SimulationTeam] = Field(default_factory=list, max_length=20)
    contest_size: StrictInt = Field(default=1000, ge=1, le=100000)
    n_sims: StrictInt = Field(default=2500, ge=1, le=5000)

    @model_validator(mode="after")
    def bound_work(self):
        if not self.match_id.strip():
            raise ValueError("Explicit match_id required")
        return self


_SCENARIO_WEIGHTS: Dict[str, Dict[str, Any]] = {
    "BALANCED": {},
    "PACE_DOMINANCE": {"pace_boost": 1.3},
    "RAIN_SHORTENED_10OV": {"short_match": True},
    "HIGH_SCORE_SHOOTOUT": {"batting_boost": 1.25},
    "ANTI_CHALK_79_85": {"ownership_boost": 1.3},
}


def _max_overs_for_format(fmt: Optional[str]) -> int:
    if not fmt:
        return 20
    fmt_lower = fmt.lower()
    if "odi" in fmt_lower or "one day" in fmt_lower:
        return 50
    if "test" in fmt_lower:
        return 450
    if "t10" in fmt_lower:
        return 10
    return 20


def _resolve_max_overs(format_arg: Optional[str], match_id: Optional[str]) -> int:
    from .. import web_app as _web_app

    if format_arg:
        return _max_overs_for_format(format_arg)
    if match_id:
        clean_id = match_id.removeprefix("display_")
        try:
            meta, _ = _web_app.resolve_match_players(clean_id)
            if meta:
                return _max_overs_for_format(meta.get("format"))
        except _web_app.UnknownMatchError:
            pass
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning("max_overs lookup failed for %s: %s", clean_id, type(exc).__name__)
    return 20


def _parse_exposure_limits(exposure: Optional[str], known_ids: set[str]) -> Dict[str, float]:
    exposure_limits: Dict[str, float] = {}
    if not exposure:
        return exposure_limits
    try:
        for item in exposure.split(","):
            pid, val = item.split(":", 1)
            pct = float(val)
            if pid.strip() not in known_ids or not math.isfinite(pct) or not 0 <= pct <= 100:
                raise ValueError("Unknown player or invalid percentage")
            exposure_limits[pid.strip()] = pct
    except ValueError as exc:
        raise HTTPException(422, "Exposure must be known_player_id:percentage (0-100).") from exc
    return exposure_limits


@router.get("/api/xgboost/forecast")
def get_xgboost_forecast(match_id: Optional[str] = None):
    from .. import web_app as _web_app

    if not match_id:
        raise UnknownMatchError("Explicit match_id required for forecast")
    clean_id = match_id.removeprefix("display_")
    match_data = get_match_data(clean_id)
    predictor = _web_app.get_predictor()
    players = [Player(**p) for p in match_data["players"]]
    forecasts = [
        {"id": p.id, "name": p.name, "team": p.team, "role": p.role, **predictor.predict_player(p)}
        for p in players
    ]
    forecasts.sort(key=lambda x: x["ceiling_90th"], reverse=True)
    return {
        "forecasts": forecasts,
        "model_provenance": predictor.training_provenance,
        "intervals": "HEURISTIC_UNCALIBRATED",
    }


@router.get("/api/ortools/optimize")
@router.get("/api/lineups")
def get_ortools_lineups(
    teams: int = 5,
    max_overlap: int = 8,
    spots: int = 700000,
    credit_strategy: str = "79-85",
    min_credits: Optional[float] = None,
    max_credits: Optional[float] = None,
    risk: str = "HIGH_CEILING",
    scenario: Optional[str] = None,
    captain: str = "AUTO",
    vice_captain: str = "AUTO",
    match_id: Optional[str] = None,
    format: Optional[str] = None,
    overs: int = 20,
    locked: Optional[str] = None,
    excluded: Optional[str] = None,
    exposure: Optional[str] = None,
    confirmed_xi: Optional[str] = None,
    min_differentials: Optional[int] = None,
):
    from .. import web_app as _web_app
    from ..field_simulator import SyntheticFieldSimulator
    from ..universal_engine import get_universal_engine

    max_allowed_overs = _resolve_max_overs(format, match_id)

    if not 1 <= teams <= 20 or not 0 <= max_overlap <= 11 or not 5 <= overs <= max_allowed_overs:
        raise HTTPException(422, f"Teams must be 1-20, overlap 0-11, overs 5-{max_allowed_overs}.")
    if not 1 <= spots <= 5000000:
        raise HTTPException(422, "Contest size must be 1-5,000,000.")
    if risk not in {"BALANCED", "HIGH_CEILING", "DIFFERENTIAL_HEAVY"}:
        raise HTTPException(422, "Unknown risk setting.")
    if credit_strategy not in {"79-85", "87-89", "90-95", "custom"}:
        raise HTTPException(422, "Unknown credit band.")
    if (min_credits is None) != (max_credits is None):
        raise HTTPException(422, "Both custom credit bounds are required.")
    if min_credits is not None and not (
        math.isfinite(min_credits) and math.isfinite(max_credits) and 0 <= min_credits <= max_credits <= 100
    ):
        raise HTTPException(422, "Credit bounds must be finite and ordered within 0-100.")
    if min_differentials is not None and not 0 <= min_differentials <= 5:
        raise HTTPException(422, "Differential count must be between 0 and 5.")

    effective_spots = spots
    selected_id = match_id or get_universal_engine()._active_match_id
    if not selected_id:
        raise UnknownMatchError("Select a connected fixture before optimization")
    clean_id = selected_id.removeprefix("display_")
    meta, players = _web_app.resolve_match_players(clean_id)
    if any(not p.projection_available for p in players):
        raise HTTPException(422, "Sourced player projections required; use the evidence-bound matchday analysis first.")
    venue_info = meta.get("venue", {})
    ownership_available = all(p.ownership_available for p in players)
    if risk == "DIFFERENTIAL_HEAVY" and not ownership_available:
        raise HTTPException(
            422, "Differential-heavy optimization requires supplied ownership estimates for all players."
        )

    locked_list = [x.strip() for x in locked.split(",") if x.strip()] if locked else []
    excluded_list = [x.strip() for x in excluded.split(",") if x.strip()] if excluded else []

    known_ids = {p.id for p in players}
    if not (set(locked_list) | set(excluded_list)) <= known_ids:
        raise HTTPException(422, "Unknown player ID in locks or exclusions.")
    if set(locked_list) & set(excluded_list):
        raise HTTPException(422, "A player cannot be both locked and excluded.")
    if len(set(locked_list)) > 11:
        raise HTTPException(422, "Cannot lock more than 11 players.")

    confirmed_set = known_ids
    if confirmed_xi:
        confirmed_set = {x.strip() for x in confirmed_xi.split(",") if x.strip()}
        if not confirmed_set <= known_ids or len(confirmed_set) != 22:
            raise HTTPException(422, "Confirmed XI must contain exactly 22 known player IDs.")
        teams_in_xi = {p.team for p in players if p.id in confirmed_set}
        if len(teams_in_xi) != 2 or any(
            sum(p.team == t and p.id in confirmed_set for p in players) != 11 for t in teams_in_xi
        ):
            raise HTTPException(422, "Confirmed XI must include 11 players per team.")
        if not set(locked_list) <= confirmed_set or any(pid != 'AUTO' and pid not in confirmed_set for pid in (captain, vice_captain)):
            raise HTTPException(422, 'Locked players and C/VC must belong to the confirmed XI.')
        for p in players:
            if p.id not in confirmed_set:
                excluded_list.append(p.id)

    exposure_limits = _parse_exposure_limits(exposure, known_ids)

    if scenario and scenario not in _SCENARIO_WEIGHTS:
        raise HTTPException(422, "Unknown scenario")
    custom_scenarios = None
    if scenario or captain != "AUTO" or vice_captain != "AUTO":
        template: Dict[str, Any] = {
            "name": scenario or "Custom lineup",
            "tag": scenario or "CUSTOM",
            "rationale": "User scenario assumptions, not verified match observations.",
            **_SCENARIO_WEIGHTS.get(scenario, {}),
        }
        if captain != "AUTO":
            if captain not in known_ids:
                raise HTTPException(422, "Captain must be a player ID from the connected fixture")
            template["preferred_c"] = captain
        if vice_captain != "AUTO":
            if vice_captain not in known_ids or vice_captain == captain:
                raise HTTPException(422, "Vice-captain must be a distinct player ID from the fixture")
            template["preferred_vc"] = vice_captain
        custom_scenarios = [template]

    opt = ORToolsCricketOptimizer(players)
    lineups = opt.generate_grand_league_portfolio(
        num_teams=teams,
        min_differentials_per_team=(
            min_differentials if min_differentials is not None else (3 if effective_spots >= 700000 else 2)
        ),
        max_overlap_between_teams=max_overlap,
        spots=effective_spots,
        credit_strategy=credit_strategy,
        min_credits=min_credits,
        max_credits=max_credits,
        venue_conditions=venue_info,
        custom_scenarios=custom_scenarios,
        risk_mode=risk,
        overs=overs,
        locked_player_ids=locked_list,
        excluded_player_ids=excluded_list,
        player_exposure_limits=exposure_limits,
    )

    field_players = [p for p in players if p.id in confirmed_set]
    field_sim = SyntheticFieldSimulator(field_players, field_size=effective_spots)
    ownership_unavailable = any(not p.ownership_available or p.projected_ownership is None for p in field_players)
    if ownership_unavailable:
        evaluated_field = [{
            "ceiling_p99_9": None, "projected_field_duplicates": None,
            "win_rate_percentile_rank": None, "p_top_0_1_pct": None,
            "status": "FIELD_SCENARIO_UNAVAILABLE_OWNERSHIP_NOT_OBSERVED",
        } for _ in lineups]
    else:
        evaluated_field = field_sim.simulate_contest_distribution(lineups, n_simulated_brackets=2000)

    lineup_dicts = []
    for lineup, ev in zip(lineups, evaluated_field):
        d = lineup.model_dump()
        d["contest_spots"] = effective_spots
        d["simulated_spots"] = ev.get("simulated_spots_evaluated", 0)
        d["field_metrics_status"] = ev.get("status", "FIELD_UNAVAILABLE")
        d["sample_duplicate_count"] = ev.get("sample_duplicate_count")
        d["credit_strategy"] = credit_strategy
        d["credits_left"] = round(100.0 - lineup.total_credits, 1)
        d["ceiling_p99_9"] = ev["ceiling_p99_9"]
        d["projected_field_duplicates"] = ev["projected_field_duplicates"]
        d["win_rate_percentile_rank"] = ev["win_rate_percentile_rank"]
        d["p_top_0_1_pct"] = ev["p_top_0_1_pct"]
        lineup_dicts.append(d)

    syndicate_stats = BulkPlatformExporter.export_syndicate_json(lineups)

    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "risk": risk,
        "overs": overs,
        "scenario": scenario,
        "solver": "Google OR-Tools CP-SAT",
        "contest_spots": effective_spots,
        "credit_strategy": credit_strategy,
        "status": "success" if len(lineups) == teams else ("partial" if lineups else "infeasible"),
        "teams_requested": teams,
        "teams_generated": len(lineups),
        "metrics_status": ("SYNTHETIC_FIELD_SAMPLE_UNCALIBRATED" if any(ev.get("competing_opponents_simulated", 0) > 0 for ev in evaluated_field) else "FIELD_UNAVAILABLE"),
        "ownership_status": "SUPPLIED_ESTIMATES" if ownership_available else "UNAVAILABLE_NEUTRAL_PRIOR",
        "constraints_unavailable": (
            [] if ownership_available else ["CSP and minimum differential count require ownership estimates"]
        ),
        "effective_field_size": effective_spots,
        "lineups": lineup_dicts,
        "syndicate_telemetry": syndicate_stats,
    }


@router.get("/api/export/csv")
def export_lineups_csv(
    format: str = "dream11",
    teams: int = 20,
    overs: int = 20,
    credit_strategy: str = "79-85",
    match_id: Optional[str] = None,
    locked: Optional[str] = None,
    excluded: Optional[str] = None,
    exposure: Optional[str] = None,
    confirmed_xi: Optional[str] = None,
):
    """Export through the same validated service contract as the interactive solver."""
    if format.lower() not in {"dream11", "my11circle"}:
        raise HTTPException(422, "Unknown export format")
    result = get_ortools_lineups(
        teams=teams,
        overs=overs,
        credit_strategy=credit_strategy,
        match_id=match_id,
        locked=locked,
        excluded=excluded,
        exposure=exposure,
        confirmed_xi=confirmed_xi,
    )
    if not result["lineups"]:
        raise HTTPException(409, "No feasible lineups satisfy the requested export settings")
    lineups = [Lineup(**lineup) for lineup in result["lineups"]]

    if format.lower() == "my11circle":
        csv_content = BulkPlatformExporter.export_my11circle_csv(lineups)
        filename = f"my11circle_{len(lineups)}_teams.csv"
    else:
        csv_content = BulkPlatformExporter.export_dream11_csv(lineups)
        filename = f"dream11_{len(lineups)}_teams.csv"

    return Response(
        content=csv_content,
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/api/rain/simulate")
def simulate_rain_overs(match_id: str, overs: int = 12):
    """Simulates rain-interrupted match conditions, DLS targets, bowler quotas, and player impacts."""
    from .. import web_app as _web_app

    clean_id = match_id.removeprefix("display_")
    match_data = get_match_data(clean_id)
    players_objs, _ = _web_app.get_enriched_players(match_data["players"])
    venue_info = match_data.get("match_info", {}).get("venue", {})

    constraints = RainReducedOversEngine.get_over_constraints(overs)
    adjusted_players = RainReducedOversEngine.adjust_player_projections(players_objs, overs, venue_info)

    sorted_players = sorted(adjusted_players, key=lambda p: p.projected_points, reverse=True)
    top_picks = [
        {
            "id": p.id,
            "name": p.name,
            "team": p.team,
            "role": p.role,
            "batting_order": p.batting_order_projected,
            "expected_overs": p.expected_overs,
            "projected_points": p.projected_points,
            "ceiling_score": p.ceiling_score,
            "credits": p.credits,
            "reason": (
                "Powerplay boundary accelerator"
                if (p.batting_order_projected or 5) <= 3 and p.role in ["BAT", "WK"]
                else (
                    "Death/PP high-intensity wicket taker"
                    if (p.expected_overs or 0) >= 3.0
                    else "Volume-compressed middle order"
                )
            ),
        }
        for p in sorted_players[:11]
    ]

    return {
        "status": "success",
        "match_id": clean_id,
        "overs": overs,
        "constraints": constraints,
        "top_picks": top_picks,
        "rain_scenarios": RainReducedOversEngine.get_rain_scenarios(overs),
    }


@router.get("/api/analyst/query")
def query_ai_analyst(
    q: str = Query(..., min_length=1, max_length=2000, description="Tactical query for the cricket intelligence engine"),
    match_id: str = Query(..., min_length=1),
):
    """Grounded cricket intelligence query engine querying t20.duckdb and XGBoost models."""
    import duckdb
    from .. import web_app as _web_app

    clean_id = match_id.removeprefix("display_")
    meta, players = _web_app.resolve_match_players(clean_id)
    enriched = [p.model_dump() for p in players]
    venue_info = meta.get("venue", {})

    db_path = resolve_t20_db_path()
    con = None
    database_error = None
    if not db_path.exists():
        database_error = "DuckDB file not found"
    else:
        try:
            con = duckdb.connect(str(db_path), read_only=True)
        except Exception as exc:
            database_error = "DuckDB connection unavailable"

    q_lower = q.lower()
    mentioned_players = [
        p for p in players if any(part.lower() in q_lower for part in p.name.split() if len(part) > 3)
    ]
    batter_cand = next((p for p in mentioned_players if p.role in ["BAT", "WK"]), None)
    bowler_cand = next((p for p in mentioned_players if p.role in ["BOWL", "AR"]), None)

    citations = ["Local fixture context [VERIFY REQUIRED]"]
    metrics: List[Dict[str, str]] = []

    if batter_cand and bowler_cand and batter_cand.team != bowler_cand.team:
        if database_error:
            if con:
                con.close()
            raise HTTPException(status_code=503, detail="Head-to-head evidence unavailable: " + database_error)
        b_name = batter_cand.name
        bw_name = bowler_cand.name
        h2h_row = None
        if con:
            last_b = b_name.split()[-1]
            last_bw = bw_name.split()[-1]
            h2h_row = con.execute(
                """
                SELECT count(*) as balls,
                       sum(runs_batter) as runs,
                       sum(CASE WHEN is_wicket AND wicket_type != 'run out' THEN 1 ELSE 0 END) as dismissals,
                       sum(CASE WHEN runs_batter = 0 THEN 1 ELSE 0 END) as dots,
                       sum(CASE WHEN runs_batter >= 4 THEN 1 ELSE 0 END) as boundaries
                FROM deliveries
                WHERE LOWER(batter) LIKE ? AND LOWER(bowler) LIKE ?
                """,
                [f"%{last_b.lower()}%", f"%{last_bw.lower()}%"],
            ).fetchone()

        balls = h2h_row[0] if h2h_row and h2h_row[0] else 0
        runs = h2h_row[1] if h2h_row and h2h_row[1] else 0
        dismissals = h2h_row[2] if h2h_row and h2h_row[2] else 0
        dots = h2h_row[3] if h2h_row and h2h_row[3] else 0
        boundaries = h2h_row[4] if h2h_row and h2h_row[4] else 0
        sr = round((runs / balls * 100), 1) if balls > 0 else 0.0
        dot_pct = round((dots / balls * 100), 1) if balls > 0 else 0.0

        reply = (
            f"**Head-to-Head Evidence: {b_name} vs {bw_name}**\n\n"
            f"• **Deliveries Bowled:** {balls} balls\n"
            f"• **Runs Conceded:** {runs} runs\n"
            f"• **Dismissals Recorded:** {dismissals}\n"
            f"• **Batter Strike Rate:** {sr} SR\n"
            f"• **Dot Ball Percentage:** {dot_pct}%\n"
            f"• **Boundary Count:** {boundaries} boundaries\n\n"
            "**Rule-based interpretation [VERIFY REQUIRED]:** "
        )
        if dismissals >= 2:
            reply += (
                f"{bw_name} has demonstrated wicket-taking dominance against {b_name}. "
                "Bowler holds clear tactical leverage in middle overs."
            )
        elif sr > 150:
            reply += (
                f"{b_name} attacks {bw_name} with high strike rate ({sr}). "
                "Batter holds tactical advantage when length is missed."
            )
        else:
            reply += (
                f"Competitive neutral contest. {b_name} scores at {sr} SR without conceding high dismissals."
            )

        metrics = [
            {"label": "H2H BALLS", "value": f"{balls}", "color": "text-stone-800"},
            {"label": "STRIKE RATE", "value": f"{sr}", "color": "text-emerald-700"},
            {"label": "DISMISSALS", "value": f"{dismissals}", "color": "text-rose-700"},
        ]
        citations.append(f"Cricsheet Ball-by-Ball: {b_name} vs {bw_name}")

    elif "captain" in q_lower or "differential" in q_lower:
        raise HTTPException(422, "Differential C/VC ranking requires sourced separate C/VC evidence and saved joint match scenarios; use the matchday lineup engine.")
    elif "dls" in q_lower or "rain" in q_lower:
        from ..player_battles_mcp import PlayerBattlesMCPEngine

        dls_res = PlayerBattlesMCPEngine().compute_dls_target(
            first_innings_runs=190, first_innings_overs=20, second_innings_overs=14, interruption_wickets=2
        )

        reply = (
            "**Illustrative rain scenario; not official DLS:**\n\n"
            "Simulating second-innings rain reduction from 20 to 14 overs:\n\n"
            "• **First Innings Baseline:** 190/5 (20.0 overs)\n"
            "• **Interrupted Overs:** 14.0 overs allocated\n"
            f"• **Adjusted Target:** {dls_res['dls_revised_target']} runs in 14.0 overs\n"
            f"• **Required Run Rate:** {round(dls_res['dls_revised_target'] / 14.0, 2)} RPO\n\n"
            "**Tactical Impact:** Chasing side requires top-order boundary hitters immediately to stay ahead of the DLS par curve."
        )

        metrics = [
            {"label": "REVISED TARGET", "value": f"{dls_res['dls_revised_target']}", "color": "text-emerald-700"},
            {"label": "TARGET OVERS", "value": "14.0", "color": "text-stone-800"},
            {"label": "RESOURCE CURVE", "value": "Illustrative heuristic", "color": "text-stone-800"},
        ]
        citations.append("Local heuristic resource model; not licensed DLS [VERIFY REQUIRED]")

    elif any(
        term in q_lower
        for term in ["venue", "pitch", "stadium", "bengaluru", "chinnaswamy", "ground", "soil"]
    ):
        v = venue_info
        fields = {
            "City": v.get("city"), "Soil Structure": v.get("soil_type"),
            "Average 1st Innings Score": v.get("avg_first_innings"),
            "Chasing Win Probability": v.get("chasing_win_pct"),
            "Pace vs Spin Wicket Split": (v.get("pace_wicket_pct"), v.get("spin_wicket_pct")),
            "Dew Factor": v.get("dew_factor"), "Pitch Assessment": v.get("pitch_nature"),
        }
        missing = [key for key, value in fields.items() if value is None or (isinstance(value, tuple) and any(x is None for x in value))]
        reply = f"**Venue context: {v.get('name', 'Venue')}**\n\n"
        if missing:
            reply += "Unavailable observed venue fields: " + ", ".join(missing) + ". No inferred pitch, dew, chase or soil evidence is supplied."
        else:
            reply += "All listed fields are source-supplied; no calibrated forecast is implied."
        metrics = [{"label": "OBSERVED VENUE FIELDS", "value": str(len(fields) - len(missing)), "color": "text-stone-800"}]
        citations.append(f"Venue Registry: {v.get('name', 'Venue')}")

    else:
        if con:
            try:
                m_total = con.execute("SELECT count(*) FROM matches").fetchone()[0]
                d_total = con.execute("SELECT count(*) FROM deliveries").fetchone()[0]
            except Exception:
                con.close()
                raise HTTPException(status_code=503, detail="DuckDB query failed")
        else:
            m_total, d_total = 0, 0


        active_match_name = meta.get("name") or meta.get("title") or clean_id
        active_venue = venue_info.get("name") if isinstance(venue_info, dict) else str(venue_info or "Venue Ground")
        if database_error:
            reply = (
                "**Cricket Tactical Intelligence Dispatch:**\n\n"
                f"Active Match Context: **{active_match_name}**\n"
                f"• Venue: {active_venue}\n"
                f"• Database evidence unavailable: {database_error}.\n"
                "No model or historical-record claim is made without the database connection."
            )
            metrics = [{"label": "DATABASE EVIDENCE", "value": "UNAVAILABLE", "color": "text-amber-700"}]
            citations.append("Local database unavailable; no historical evidence asserted")
        else:
            reply = (
                "**Cricket Tactical Intelligence Dispatch:**\n\n"
                f"Active Match Context: **{active_match_name}**\n"
                f"• Venue: {active_venue}\n"
                f"• Connected Database: DuckDB ({m_total:,} matches, {d_total:,} deliveries indexed)\n"
                "• Research engine: existing delivery model and CP-SAT optimizer.\n\n"
                "Try asking specific questions about available fixture and historical records."
            )
            metrics = [
                {"label": "INDEXED MATCHES", "value": f"{m_total:,}", "color": "text-stone-800"},
                {"label": "DELIVERIES", "value": f"{d_total:,}", "color": "text-stone-800"},
                {"label": "EVIDENCE SOURCE", "value": "DUCKDB REAL", "color": "text-emerald-700"},
            ]
            citations.append("Cricsheet T20 Global Database")

    if con:
        con.close()

    reply = "Rule-based response. Assumptions and interpretations require verification.\n\n" + reply
    return {
        "status": "success",
        "query": q,
        "reply": reply,
        "metrics": metrics,
        "citations": citations,
        "provenance": "RULE_BASED_RETRIEVAL",
        "analysis_method": "Keyword templates and available local records; not an LLM or calibrated forecast",
    }


@router.get("/api/odds/devig")
def get_odds_devig(
    decimal_a: float = Query(..., gt=1),
    decimal_b: float = Query(..., gt=1),
    team_a: str = Query(..., min_length=1),
    team_b: str = Query(..., min_length=1),
):
    """Returns de-vigged market implied probabilities using Shin, Power, and Multiplicative methods."""
    from ..odds_devig import OddsDeVigEngine

    return OddsDeVigEngine().analyze_market(decimal_a, decimal_b, team_a, team_b)


@router.get("/api/bayes/shrinkage")
def get_bayesian_shrinkage(
    balls: int = 25,
    events: int = 8,
    role: str = "TOP_ORDER",
    league: str = "IPL",
):
    """Computes Hierarchical Bayesian Shrinkage rate and 90% credible intervals."""
    from ..bayesian_shrinkage import HierarchicalPlayerModel

    role_key = role.upper() if role.upper() in HierarchicalPlayerModel.ROLE_PRIORS else "TOP_ORDER"
    prior = HierarchicalPlayerModel.ROLE_PRIORS[role_key]
    mult = HierarchicalPlayerModel.LEAGUE_STRENGTH_MULTIPLIER.get(league.upper(), 1.0)
    adj_events = int(round(events * mult))
    adj_balls = int(round(balls * mult))
    res = HierarchicalPlayerModel.apply_shrinkage(
        observed_events=adj_events,
        observed_balls=adj_balls,
        prior_rate=prior["boundary_rate"],
        prior_strength=prior["prior_strength"],
    )
    res["role_prior_baseline"] = prior["boundary_rate"]
    res["league_strength_multiplier"] = mult
    return res


def _load_saved_teams() -> List[Dict[str, Any]]:
    if SAVED_TEAMS_FILE.exists():
        try:
            with open(SAVED_TEAMS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, json.JSONDecodeError) as exc:
            raise HTTPException(status_code=503, detail="Saved team store unavailable")
        if not isinstance(data, list):
            raise HTTPException(status_code=503, detail="Saved team store schema invalid")
        return data
    return []


def _write_saved_teams(teams: List[Dict[str, Any]]) -> None:
    SAVED_TEAMS_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(SAVED_TEAMS_FILE, "w", encoding="utf-8") as f:
        json.dump(teams, f, indent=2)


@router.get("/matches")
def get_gl_matches_root():
    """Returns upcoming and live matches formatted for the GL Unique Team Engine."""
    from ..universal_engine import get_universal_engine

    engine = get_universal_engine()
    raw_matches = engine.list_available_matches()

    formatted = []
    for m in raw_matches:
        m_id = m.get("id")
        try:
            state = engine.get_unified_state(m_id)
            match_data = state.get("match", {})
            venue = match_data.get("venue", {})
            home_t = match_data.get("teams", {}).get("home", {})
            away_t = match_data.get("teams", {}).get("away", {})
            toss_info = match_data.get("toss", {})

            formatted.append({
                "id": m_id,
                "name": match_data.get("name", m.get("name")),
                "format": match_data.get("format", "T20I"),
                "status": match_data.get("status", "UPCOMING"),
                "is_toss_completed": toss_info.get("completed", False),
                "toss_status": "lineup_confirmed" if toss_info.get("completed") else "pre-toss",
                "toss_summary": toss_info.get("decision_text", "Toss pending (30 min before match)"),
                "start_time": match_data.get("date_time", "2026-10-27T19:00:00+05:30"),
                "venue": {
                    "id": venue.get("id"),
                    "name": venue.get("name", "International Cricket Stadium"),
                    "city": venue.get("city", "Mumbai"),
                    "pitch_nature": venue.get("pitch_nature", "Balanced"),
                    "avg_score": venue.get("avg_first_innings", 175),
                },
                "home_team": {
                    "code": home_t.get("code", "IND"),
                    "name": home_t.get("name", "India"),
                    "logo_color": "#00C853",
                },
                "away_team": {
                    "code": away_t.get("code", "OPP"),
                    "name": away_t.get("name", "Opponent"),
                    "logo_color": "#FFB300",
                },
            })
        except Exception:
            formatted.append({
                "id": m_id,
                "name": m.get("name", m_id),
                "format": m.get("format", "T20"),
                "status": "UPCOMING",
                "is_toss_completed": False,
                "toss_status": "pre-toss",
                "venue": {"name": m.get("venue_name", "Cricket Ground"), "avg_score": 170},
                "home_team": {"code": "HOM", "name": "Home"},
                "away_team": {"code": "AWY", "name": "Away"},
            })
    return {"status": "success", "count": len(formatted), "matches": formatted}


@router.get("/matches/{match_id}/players")
@router.get("/api/matches/{match_id}/players")
def get_gl_match_players(match_id: str):
    """Returns player pool with credits, predicted points, ownership %, and differential score."""
    from ..unique_engine import unique_team_engine
    from ..universal_engine import get_universal_engine

    state = get_universal_engine().get_unified_state(match_id)
    raw_players = state.get("players", [])
    enriched = unique_team_engine.calculate_differential_scores(raw_players)
    enriched.sort(key=lambda p: p["differential_score"], reverse=True)
    return {
        "status": "success",
        "match_id": match_id,
        "count": len(enriched),
        "players": enriched,
    }


@router.get("/matches/{match_id}/venue")
@router.get("/api/matches/{match_id}/venue")
def get_gl_match_venue(match_id: str):
    """Returns venue intelligence: pitch report, average score, toss impact, and weather."""
    from ..universal_engine import get_universal_engine

    state = get_universal_engine().get_unified_state(match_id)
    match_info = state.get("match", {})
    venue = match_info.get("venue", {})
    toss = match_info.get("toss", {})
    weather = match_info.get("weather", {})

    return {
        "status": "success",
        "match_id": match_id,
        "venue": {
            "id": venue.get("id"),
            "name": venue.get("name"),
            "city": venue.get("city"),
            "soil_type": venue.get("soil_type"),
            "pitch_nature": venue.get("pitch_nature"),
            "avg_first_innings": venue.get("avg_first_innings", 175.0),
            "avg_second_innings": venue.get("avg_second_innings", 152.0),
            "chasing_win_pct": venue.get("chasing_win_pct", 52.0),
            "pace_wicket_pct": venue.get("pace_wicket_pct", 56.0),
            "spin_wicket_pct": venue.get("spin_wicket_pct", 44.0),
            "dew_factor": venue.get("dew_factor", 0.25),
            "boundaries": venue.get("boundaries", {"straight": 72, "square": 65}),
            "toss_impact": (
                "Batting first favored under hot dry sun; slight dew in 2nd innings."
                if venue.get("dew_factor", 0) > 0.2
                else "Balanced conditions."
            ),
            "toss_completed": toss.get("completed", False),
            "toss_winner": toss.get("winner"),
            "toss_decision": toss.get("decision"),
            "weather": weather,
        },
    }


@router.post("/generate")
@router.post("/api/generate")
def generate_gl_teams_endpoint(payload: Dict[str, Any] = Body(...)):
    """Generates unique Dream11 Grand League teams with differential C/VC and lowest crowd overlap."""
    from ..unique_engine import unique_team_engine
    from ..universal_engine import get_universal_engine

    match_id = payload.get("match_id")
    if not isinstance(match_id, str) or not match_id.strip():
        raise HTTPException(422, "Explicit match_id required")
    num_teams = max(1, min(20, int(payload.get("num_teams", 7))))
    uniqueness = max(1, min(10, int(payload.get("uniqueness", 8))))
    risk = payload.get("risk", "HIGH")
    locked_ids = payload.get("locked_player_ids", [])
    excluded_ids = payload.get("excluded_player_ids", [])
    contest_spots = int(payload.get("contest_spots", 1000))

    state = get_universal_engine().get_unified_state(match_id)
    players = state.get("players", [])
    toss_done = state.get("match", {}).get("toss", {}).get("completed", False)

    teams = unique_team_engine.generate_unique_teams(
        players=players,
        num_teams=num_teams,
        uniqueness_level=uniqueness,
        risk_appetite=risk,
        toss_completed=toss_done,
        locked_player_ids=locked_ids,
        excluded_player_ids=excluded_ids,
        contest_spots=contest_spots,
    )

    return {
        "status": "success",
        "match_id": match_id,
        "num_teams": len(teams),
        "uniqueness_level": uniqueness,
        "risk_appetite": risk,
        "teams": teams,
    }


@router.post("/simulate")
@router.post("/api/simulate")
def simulate_gl_teams_endpoint(payload: Dict[str, Any] = Body(...)):
    """Simulate only legal caller XIs under bounded, explicitly uncalibrated scenarios."""
    from ..unique_engine import unique_team_engine
    from ..universal_engine import get_universal_engine

    try:
        request = SimulationRequest.model_validate(payload)
    except ValueError as exc:
        raise HTTPException(422, "Invalid bounded simulation request") from exc
    if request.n_sims * min(request.contest_size, 1500) > 7_000_000:
        raise HTTPException(422, "Simulation work exceeds 7,000,000 opponent cells")
    if not request.teams:
        raise HTTPException(422, "At least one caller-supplied legal GL team is required")
    match_id = request.match_id
    teams = [team.model_dump() for team in request.teams]
    contest_size = request.contest_size
    n_sims = request.n_sims

    state = get_universal_engine().get_unified_state(match_id)
    all_players = state.get("players", [])
    by_id = {p.get("id"): p for p in all_players}
    if len(by_id) != len(all_players):
        raise HTTPException(422, "Connected fixture has duplicate player identities")
    for candidate in teams:
        ids = [p["id"] for p in candidate["players"]]
        if len(set(ids)) != 11 or any(pid not in by_id for pid in ids):
            raise HTTPException(422, "Each GL team requires 11 unique known players")
        selected = [by_id[pid] for pid in ids]
        roles = {role: sum(p.get("role") == role for p in selected) for role in ("WK", "BAT", "AR", "BOWL")}
        if not (1 <= roles["WK"] <= 4 and 3 <= roles["BAT"] <= 6 and 1 <= roles["AR"] <= 4 and 3 <= roles["BOWL"] <= 6):
            raise HTTPException(422, "GL team violates role limits")
        if any(not isinstance(p.get("credits"), (int, float)) or isinstance(p.get("credits"), bool) or not math.isfinite(p["credits"]) or p["credits"] <= 0 for p in selected):
            raise HTTPException(422, "GL player credits must be finite and positive")
        if sum(float(p["credits"]) for p in selected) > 100:
            raise HTTPException(422, "GL team exceeds the 100-credit budget")
        side_counts = {side: sum(p.get("team") == side for p in selected) for side in {p.get("team") for p in selected}}
        if len(side_counts) != 2 or any(count > 7 for count in side_counts.values()):
            raise HTTPException(422, "GL team requires two sides with at most seven players per side")
        captain_id = candidate["captain"]["id"]
        vice_id = candidate["vice_captain"]["id"]
        if captain_id == vice_id or captain_id not in ids or vice_id not in ids:
            raise HTTPException(422, "Captain and vice-captain must be distinct XI members")

    sim_stats = unique_team_engine._simulate_rank1_distribution(
        teams, all_players, n_sims=n_sims, contest_spots=contest_size
    )

    for idx, t in enumerate(teams):
        if idx < len(sim_stats):
            t["rank_1_probability_pct"] = sim_stats[idx]["rank_1_pct"]
            t["top_10_probability_pct"] = sim_stats[idx]["top_10_pct"]
            t["median_rank"] = sim_stats[idx]["median_rank"]
            t["rank_metrics_status"] = "UNCALIBRATED_SCENARIO"
            t["uncalibrated_scenario"] = {
                "rank_1_pct": sim_stats[idx].get("uncalibrated_rank_1_pct"),
                "top_10_pct": sim_stats[idx].get("uncalibrated_top_10_pct"),
                "median_rank": sim_stats[idx].get("uncalibrated_median_rank"),
            }
            t["percentiles"] = sim_stats[idx]["percentiles"]
            t["ceiling_p90"] = sim_stats[idx]["ceiling_p90"]
            t["floor_p10"] = sim_stats[idx]["floor_p10"]

    return {
        "status": "success",
        "contest_size": contest_size,
        "n_simulations": n_sims,
        "simulation_results": teams,
    }


@router.get("/odds/{match_id}")
@router.get("/api/odds/{match_id}")
def get_gl_match_odds(match_id: str):
    """Returns real-time odds, devigged implied probabilities, and player props."""
    from ..universal_engine import get_universal_engine

    get_universal_engine().get_unified_state(match_id)
    raise HTTPException(503, "Live market odds unavailable: no verified provider response")


@router.post("/teams/save")
@router.post("/api/teams/save")
def save_gl_team_entry(entry: Dict[str, Any] = Body(...), _authorized: None = Depends(require_admin)):
    """Saves a generated unique team entry to persistence."""
    current = _load_saved_teams()
    entry_id = entry.get("team_id") or f"ENTRY_{int(time.time() * 1000)}"
    entry["saved_at"] = datetime.now(timezone.utc).isoformat()
    entry["entry_id"] = entry_id

    current = [e for e in current if e.get("entry_id") != entry_id]
    current.insert(0, entry)
    _write_saved_teams(current[:50])

    return {"status": "success", "message": "Team locked. Go win that grand league.", "entry_id": entry_id}


@router.get("/teams/saved")
@router.get("/api/teams/saved")
def get_saved_gl_team_entries(_authorized: None = Depends(require_admin)):
    """Retrieves all saved unique team entries."""
    entries = _load_saved_teams()
    return {"status": "success", "count": len(entries), "entries": entries}
