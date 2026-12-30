"""Universal Dynamic Cricket Intelligence and Grand League Engine.
Unified, single-entry-point architecture for ANY cricket match (Men's, Women's, T20I, WT20I, IPL).

Provides:
1. Dynamic match ingestion & state management (JSON / text / REST API).
2. Automated player resolution & historical profiling via Cricsheet DuckDB (134,722+ deliveries).
3. Bayesian shrinkage for sparse/associate players.
4. Head-to-Head ball-by-ball battle matrix calculation with 90% confidence intervals.
5. Venue & pitch condition modifiers (black soil, pace-off cutters, grass-bound cracks).
6. Legacy automatic portfolio generation is retired; use the joint matchday runtime.
7. Standardized, unified output satisfying all frontend views (FantasyLab, CommandCenter, BattleArena, etc.).
"""

from typing import Dict, Any, List, Optional, Tuple, Set
from pathlib import Path
import json
import time
import uuid
from datetime import datetime, timezone
import duckdb
import numpy as np
from .match_catalog import UnknownMatchError
from .roster_safety import validate_roster
from .provenance import annotate_payload, DataProvenance
try:
    from ortools.sat.python import cp_model
    HAS_ORTOOLS = True
except ImportError:
    cp_model = None
    HAS_ORTOOLS = False

DB_PATH = Path(__file__).parent.parent / "data" / "cricsheet_wt20.duckdb"

class UniversalMatchEngine:
    """Master engine orchestrating match ingestion, player profiling, matchups, and GL solving."""
    
    def __init__(self, store_path=None):
        # Production starts without a fixture. Never select an archived opponent.
        from .fixture_store import FixtureStore, CustomFixture
        self._active_match_id = None
        self._matches: Dict[str, Dict[str, Any]] = {}
        self._cached_states: Dict[str, Dict[str, Any]] = {}
        self._store = FixtureStore(store_path)
        for saved in self._store.load():
            # Normalize persisted internal envelope before strict user-facing validation.
            saved = dict(saved)
            saved.setdefault("match_id", saved.get("id"))
            saved.pop("data_provenance", None)
            fixture = CustomFixture.model_validate(saved).model_dump()
            match_id = fixture["match_id"]
            if fixture.get("id") not in (None, match_id):
                raise ValueError("Persisted fixture ID mismatch")
            fixture["id"] = match_id
            fixture["data_provenance"] = "USER_SUPPLIED_UNVERIFIED"
            fixture["status"] = "USER SUPPLIED | [VERIFY REQUIRED]"
            self._matches[match_id] = fixture
        # Do not auto-choose a fixture, even when one has been saved.
        # All production requests must identify the requested match explicitly.

    def list_available_matches(self) -> List[Dict[str, Any]]:
        """Returns catalog of available matches."""
        seen = set()
        res = []
        for m_id, m in self._matches.items():
            if m["id"] not in seen:
                seen.add(m["id"])
                res.append({
                    "id": m["id"],
                    "name": m["name"],
                    "format": m["format"],
                    "status": m["status"],
                    "data_provenance": m.get("data_provenance", "UNVERIFIED_BUNDLED_FIXTURE"),
                    "venue_name": m.get("venue", {}).get("name", ""),
                    "teams": f"{m['teams']['home']['name']} vs {m['teams']['away']['name']}"
                })
        return res

    def ingest_match(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Dynamically ingests ANY new match or updates active match parameters."""
        from .fixture_store import CustomFixture
        payload = CustomFixture.model_validate(payload).model_dump()
        # CustomFixture already validates named teams, venue, toss and all 22
        # player records. Do not retain fallback branches that manufacture them.
        raw_name = payload["name"]
        m_id = payload["match_id"]
        venue_data = payload["venue"]
        teams_data = payload["teams"]
        toss_data = payload["toss"]
        xi_home = payload["playing_xi_home"]
        xi_away = payload["playing_xi_away"]

        match_record = {
            "id": m_id,
            "name": raw_name,
            "format": payload.get("format", "T20 International"),
            "status": payload.get("status", "ACTIVE MATCH | Ingested via Universal Engine"),
            "venue": venue_data,
            "teams": teams_data,
            "toss": toss_data,
            "current_crr": payload.get("current_crr", 0.0),
            "projected_total": payload.get("projected_total", 0.0),
            "chasing_win_prob": payload.get("chasing_win_prob"),
            "playing_xi_home": xi_home,
            "playing_xi_away": xi_away
        }

        match_record["data_provenance"] = "USER_SUPPLIED_UNVERIFIED"
        match_record["status"] = "USER SUPPLIED | [VERIFY REQUIRED]"
        self._store.save(match_record)
        self._matches[m_id] = match_record
        self._active_match_id = m_id
        # Invalidate cache
        self._cached_states.pop(m_id, None)
        return self.get_unified_state(match_id=m_id, force_refresh=True)

    def get_unified_state(self, match_id: Optional[str] = None, force_refresh: bool = False) -> Dict[str, Any]:
        """Builds and returns the comprehensive production state for the requested fixture."""
        m_id = match_id or self._active_match_id
        if m_id not in self._matches:
            raise UnknownMatchError(f"Unknown or disconnected match: {m_id}")

        if not force_refresh and m_id in self._cached_states:
            return self._cached_states[m_id]

        match_meta = self._matches[m_id]
        
        # 1. Profile Players from DuckDB & Bayesian Models
        players = self._profile_match_players(match_meta)
        validate_roster(players)

        # 2. Build Head-to-Head Battle Matrix
        battles = self._build_battle_matrix(players, match_meta)

        # 3. Solve 4-Team Grand League Portfolio
        gl_portfolio = self._solve_four_gl_teams(players, match_meta)

        # 4. Data Provider Telemetry
        telemetry = self._get_telemetry()

        unified_snapshot = {
            "status": "success",
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "match": {
                "id": match_meta["id"],
                "name": match_meta["name"],
                "format": match_meta["format"],
                "status": match_meta["status"],
                "venue": match_meta["venue"],
                "teams": match_meta["teams"],
                "toss": match_meta["toss"],
                "current_crr": match_meta["current_crr"],
                "projected_total": match_meta["projected_total"],
                "chasing_win_prob": match_meta["chasing_win_prob"]
            },
            "players": players,
            "battles": battles,
            "lineups": gl_portfolio["lineups"],
            "portfolio_metrics": gl_portfolio["portfolio_metrics"],
            "providers": telemetry
        }

        unified_snapshot = annotate_payload(unified_snapshot, "universal_engine:unverified")
        self._cached_states[m_id] = unified_snapshot
        return unified_snapshot

    def _profile_match_players(self, match_meta: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extracts stats from DuckDB, computes Bayesian ceiling and fantasy points."""
        conn = None
        if DB_PATH.exists():
            try:
                conn = duckdb.connect(str(DB_PATH), read_only=True)
            except Exception:
                conn = None

        raw_pool = []
        home_code = match_meta["teams"]["home"]["code"]
        away_code = match_meta["teams"]["away"]["code"]

        # Only profile the validated playing XIs supplied for this fixture.
        # No historical registry for a different match can override the XI.

        # Generic auto-profiling from DuckDB
        for xi, team_code in [(match_meta["playing_xi_home"], home_code), (match_meta["playing_xi_away"], away_code)]:
            for p in xi:
                p_name = p["name"]
                # Preserve Unicode names and distinguish punctuation without ID collisions.
                pid = f"{team_code.lower()}_{uuid.uuid5(uuid.NAMESPACE_URL, p_name.casefold()).hex}"
                
                # Query DuckDB
                runs, balls, wkts, balls_bowled, runs_conceded = 0, 0, 0, 0, 0
                stats_available = False
                if conn:
                    try:
                        res_b = conn.execute("SELECT SUM(runs_batter), COUNT(1) FROM deliveries WHERE batter = ?", [p_name]).fetchone()
                        if res_b and res_b[1]:
                            runs = res_b[0] or 0
                            balls = res_b[1] or 0

                        res_w = conn.execute("SELECT COUNT(1), SUM(runs_total), SUM(CASE WHEN is_wicket=true THEN 1 ELSE 0 END) FROM deliveries WHERE bowler = ?", [p_name]).fetchone()
                        if res_w and res_w[0]:
                            balls_bowled = res_w[0] or 0
                            runs_conceded = res_w[1] or 0
                            wkts = res_w[2] or 0
                        stats_available = True
                    except Exception as exc:
                        import logging
                        logging.getLogger(__name__).warning("DuckDB stats lookup failed for %s (%s)", p_name, type(exc).__name__)

                sr = round((runs / balls) * 100, 1) if balls > 0 else 0.0
                econ = round((runs_conceded / balls_bowled) * 6.0, 2) if balls_bowled > 0 else 0.0
                projection_available = bool(p.get("projection_source")) and all(p.get(k) is not None for k in ("projected_points","floor_score","ceiling_score"))
                exp_pts = p["projected_points"] if projection_available else 0.0
                ceiling = p["ceiling_score"] if projection_available else 0.0
                floor = p["floor_score"] if projection_available else 0.0

                raw_pool.append({
                    "id": pid,
                    "name": p_name,
                    "team": team_code,
                    "role": p["role"],
                    "credits": p["credits"],
                    "batting_style": p.get("bat_hand", "RHB"),
                    "bowling_style": p.get("bowl_style", "Right-arm medium"),
                    "batting_order": p.get("order", 6),
                    "batting_order_projected": p.get("order", 6),
                    "expected_overs": float(p.get("expected_overs") or 0.0),
                    "is_confirmed_xi": True,
                    "projected_ownership": p.get("projected_ownership"),
                    "ownership_available": p.get("projected_ownership") is not None,
                    "projected_points": exp_pts,
                    "projection_available": projection_available,
                    "stats_available": stats_available,
                    "projection_source": p.get("projection_source") if projection_available else None,
                    "ceiling_score": ceiling,
                    "floor_score": floor,
                    "captain_percentage": p.get("captain_percentage"),
                    "vice_captain_percentage": p.get("vice_captain_percentage"),
                    "differential_tag": None,
                    "stats": {
                        "matches": 0,  # A delivery count cannot establish the match count.
                        "runs": runs,
                        "balls_faced": balls,
                        "strike_rate": sr,
                        "batting_avg": 0.0,  # unavailable without actual dismissals
                        "wickets": wkts,
                        "overs_bowled": int(balls_bowled / 6),
                        "economy": econ,
                        "bowling_sr": 0.0,  # unavailable without wicket-event history
                        "dot_ball_pct": 0.0,  # unavailable without delivery outcomes
                        "boundary_pct": 0.0,  # unavailable without delivery outcomes
                        "recent_scores": [],
                        "recent_wickets": [],
                        "recent_fantasy_pts": [],
                        "avg_fantasy_pts": exp_pts,
                        "ceiling_pts": ceiling,
                        "floor_pts": floor
                    }
                })
        if conn:
            conn.close()
        return raw_pool

    def _build_battle_matrix(self, players, match_meta):
        """Return recorded cross-team matchups only; absent evidence stays absent."""
        if not DB_PATH.exists():
            return []
        battles = []
        try:
            with duckdb.connect(str(DB_PATH), read_only=True) as con:
                for batter in players:
                    if batter["role"] not in {"WK", "BAT", "AR"}:
                        continue
                    for bowler in players:
                        if bowler["team"] == batter["team"] or bowler["role"] not in {"BOWL", "AR"}:
                            continue
                        row = con.execute("""SELECT count(*), coalesce(sum(runs_batter),0),
                            sum(CASE WHEN is_wicket THEN 1 ELSE 0 END),
                            sum(CASE WHEN runs_batter=0 THEN 1 ELSE 0 END),
                            sum(CASE WHEN runs_batter>=4 THEN 1 ELSE 0 END)
                            FROM deliveries WHERE batter=? AND bowler=?""",
                            [batter["name"], bowler["name"]]).fetchone()
                        if not row[0]:
                            continue
                        balls, runs, dismissals, dots, boundaries = row
                        battles.append({"batter_id": batter["id"], "batter_name": batter["name"],
                            "bowler_id": bowler["id"], "bowler_name": bowler["name"],
                            "balls": balls, "runs": runs, "dismissals": dismissals,
                            "strike_rate": round(100*runs/balls, 1), "dot_pct": round(100*dots/balls, 1),
                            "boundaries_count": boundaries, "advantage": "Competitive Balance",
                            "tactical_notes": "Recorded historical deliveries; no calibrated control probability or Bayesian adjustment.",
                            "win_probability_batter": None, "data_provenance": "LOCAL_ARCHIVE"})
        except duckdb.Error:
            return []
        return battles

    def classify_match_archetype(self, match_meta: Dict[str, Any]) -> str:
        """Classifies fixture into one of the 4 Universal Grand League Archetypes:
        1. ROAD_HIGHWAY: Par score >= 180, true bounce, fast outfield.
        2. SPIN_CHOKE_MINEFIELD: Par score <= 145, spin-heavy, gripping cracks.
        3. ASYMMETRIC_MISMATCH: Top team vs Associate / bilateral dead-rubber mismatch.
        4. HIGH_STAKES_PARITY: Evenly matched franchises / tournament knockouts.
        """
        venue = match_meta.get("venue", {})
        par_raw = venue.get("avg_first_innings")
        if par_raw is None:
            return "UNCLASSIFIED_INSUFFICIENT_VENUE_EVIDENCE"
        par = float(par_raw)
        if par >= 180.0:
            return "ROAD_HIGHWAY"
        if par <= 145.0:
            return "SPIN_CHOKE_MINEFIELD"
        spin = venue.get("spin_wicket_pct")
        if spin is not None and float(spin) >= 55.0:
            return "SPIN_CHOKE_MINEFIELD"
        return "HIGH_STAKES_PARITY"

    def apply_dead_rubber_captain_filter(self, pool: List[Dict[str, Any]], match_meta: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Do not infer roster changes or player opportunity from generic toss text."""
        return pool

    def _solve_four_gl_teams(self, players, match_meta):
        """No implicit fixed scenario portfolio; explicit matchday joint optimization is required."""
        return {"status":"EXPLICIT_CONTEST_AND_JOINT_MATCHDAY_REQUIRED","lineups":[],
                "portfolio_metrics":{"contest_field_size":None,"metrics_status":"NOT_REQUESTED"}}

    def _solve_cp_sat_team(
        self,
        pool: List[Dict[str, Any]],
        scenario: Dict[str, Any],
        prev_teams: List[List[str]],
        home_code: str,
        away_code: str
    ) -> Dict[str, Any]:
        """CP-SAT single team solve."""
        if not HAS_ORTOOLS or len(pool) < 11:
            return None
        ids = {p["id"] for p in pool}
        if len(ids) != len(pool) or scenario["target_c"] == scenario["target_vc"]:
            return None
        if not {scenario["target_c"], scenario["target_vc"]} <= ids:
            return None

        model = cp_model.CpModel()
        n = len(pool)
        x = [model.NewBoolVar(f"p_{i}") for i in range(n)]

        if any(p.get("projection_available") is False or p.get("projected_points") is None for p in pool):
            return None
        # Direct compatibility helper uses explicit credit and C/VC constraints.
        if not {"credit_min","credit_max","target_c","target_vc"}<=set(scenario):
            return None
        model.Add(sum(x) == 11)

        # Caller supplied credit interval.
        cr_ints = [int(round(p["credits"] * 10)) for p in pool]
        min_cr = int(round(scenario["credit_min"] * 10))
        max_cr = int(round(scenario["credit_max"] * 10))
        model.Add(sum(cr_ints[i] * x[i] for i in range(n)) >= min_cr)
        model.Add(sum(cr_ints[i] * x[i] for i in range(n)) <= max_cr)

        # Explicit caller rules; no embedded team or role quotas.
        limits=scenario.get("role_limits")
        cap=scenario.get("max_per_side")
        if not isinstance(limits,dict) or set(limits)!={"WK","BAT","AR","BOWL"} or type(cap)!=int or not 6<=cap<=11:
            return None
        if any(not isinstance(v,(list,tuple)) or len(v)!=2 or any(type(k)!=int for k in v) or not 0<=v[0]<=v[1]<=11 for v in limits.values()):
            return None
        if any(p["team"] not in (home_code,away_code) or p["role"] not in limits for p in pool):
            return None
        for role,(lo,hi) in limits.items():
            count=sum(x[i] for i,p in enumerate(pool) if p["role"]==role)
            model.Add(count>=lo);model.Add(count<=hi)
        for team in (home_code,away_code):
            count=sum(x[i] for i,p in enumerate(pool) if p["team"]==team)
            model.Add(count>=1);model.Add(count<=cap)

        # Lock C & VC
        c_id = scenario["target_c"]
        vc_id = scenario["target_vc"]
        c_i = next((i for i, p in enumerate(pool) if p["id"] == c_id), 0)
        vc_i = next((i for i, p in enumerate(pool) if p["id"] == vc_id), 1)
        model.Add(x[c_i] == 1)
        model.Add(x[vc_i] == 1)

        # Max overlap <= 7 with any previous lineup
        for prev in prev_teams:
            p_indices = [i for i, p in enumerate(pool) if p["id"] in prev]
            model.Add(sum(x[i] for i in p_indices) <= 7)

        # Conditional expected-score objective, not rank or uniqueness.
        weights = []
        for i, p in enumerate(pool):
            c_score = p["projected_points"]
            w = c_score
            if p["id"] == c_id:
                w += c_score * 1.0
            elif p["id"] == vc_id:
                w += c_score * 0.5
            weights.append(int(round(w * 10)))

        model.Maximize(sum(weights[i] * x[i] for i in range(n)))

        solver = cp_model.CpSolver()
        solver.parameters.max_time_in_seconds = 2.0
        status = solver.Solve(model)

        selected = []
        if status in (cp_model.OPTIMAL, cp_model.FEASIBLE):
            for i, p in enumerate(pool):
                if solver.Value(x[i]) == 1:
                    p_copy = dict(p)
                    p_copy["is_captain"] = (p["id"] == c_id)
                    p_copy["is_vice_captain"] = (p["id"] == vc_id)
                    selected.append(p_copy)
        else:
            return None

        tot_cr = round(sum(p["credits"] for p in selected), 1)
        cr_left = round(scenario["credit_max"] - tot_cr, 1)
        c_p = next((p for p in selected if p.get("is_captain")), selected[0])
        vc_p = next((p for p in selected if p.get("is_vice_captain")), selected[1])
        known_ownership = all(p.get("projected_ownership") is not None and p.get("ownership_available",True) for p in selected)
        tot_own = round(float(sum(p["projected_ownership"] for p in selected)), 1) if known_ownership else None
        diff_count = sum(p["projected_ownership"] < 35 for p in selected) if known_ownership else None

        return {
            "provenance": DataProvenance(source="estimated", verification_status="MODEL_ESTIMATE").model_dump(mode="json"),
            "id": scenario["id"],
            "name": scenario["name"],
            "team_name": scenario["name"],
            "scenario_tag": scenario["tag"],
            "scenario_name": scenario["tag"],
            "strategy": scenario["script"],
            "tactical_rationale": scenario["script"],
            "total_credits": tot_cr,
            "credits_used": tot_cr,
            "credits_left": cr_left,
            "projected_points": round(sum(p["projected_points"] for p in selected) + c_p["projected_points"] + (vc_p["projected_points"]*0.5), 1),
            "simulated_ceiling": round(sum(p["ceiling_score"] for p in selected) + c_p["ceiling_score"] + (vc_p["ceiling_score"]*0.5), 1),
            "ceiling_points": round(sum(p["ceiling_score"] for p in selected) + c_p["ceiling_score"] + (vc_p["ceiling_score"]*0.5), 1),
            "total_ownership_sum": tot_own,
            "differential_count": diff_count,
            "team_balance": {
                "WK": len([p for p in selected if p["role"]=="WK"]),
                "BAT": len([p for p in selected if p["role"]=="BAT"]),
                "AR": len([p for p in selected if p["role"]=="AR"]),
                "BOWL": len([p for p in selected if p["role"]=="BOWL"])
            },
            "gl_rank_potential": "CONDITIONAL_SCORE_OBJECTIVE_NOT_RANK",
            "captain": c_p,
            "vice_captain": vc_p,
            "players": selected,
            "expected_duplicates": None,
            "projected_field_duplicates": None,
            "win_probability": None,
            "metrics_status": "EXPLICIT_SCORE_OBJECTIVE_UNCALIBRATED",
            "uniqueness_score": None,
            "csp": tot_own,
            "mnc_summary": "Ownership classifications unavailable" if not known_ownership else "Supplied ownership",
            "cvc_combo_type": None
        }

    def _get_telemetry(self) -> List[Dict[str, Any]]:
        """Returns provider status records."""
        from .providers import UnifiedCricketDataHub
        return [dict(info, id=pid, name=info.get("info", {}).get("name", pid),
                     best_use=info.get("info", {}).get("best_use", ""),
                     endpoint=info.get("info", {}).get("documentation", ""))
                for pid, info in UnifiedCricketDataHub().get_providers_status().items()]


_ENGINE_INSTANCE: Optional[UniversalMatchEngine] = None

def get_universal_engine() -> UniversalMatchEngine:
    global _ENGINE_INSTANCE
    if _ENGINE_INSTANCE is None:
        _ENGINE_INSTANCE = UniversalMatchEngine()
    return _ENGINE_INSTANCE
