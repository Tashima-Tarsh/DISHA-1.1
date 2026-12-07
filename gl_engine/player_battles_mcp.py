"""Player Battles, Advanced Matchups & Model Context Protocol (MCP) Server Integration.
Implements the core analytical capabilities of:
- PitchNama & cricketstats: Batter vs Bowler head-to-head match-up matrix, dismissals, strike rates.
- cricket-mcp & cricketstudio-mcp: Standardized Model Context Protocol (MCP) tool schemas & execution endpoints.
- duckworth-mcp: Duckworth-Lewis-Stern (DLS) standard mathematical resource calculation for weather interruptions.
- Cricket-Intelligence-Lab, Dashboard & cric-metrics:
  Advanced metrics (True Strike Rate, Dot Ball Pressure, Phase-Wise Matchup Heatmaps, Death Over Leverage).
"""

from typing import Dict, Any, List, Optional, Tuple
import math
from dataclasses import dataclass, asdict

try:
    from pydantic import BaseModel, Field
except ImportError:
    class BaseModel:
        def model_dump(self):
            return {k: v for k, v in self.__dict__.items() if not k.startswith('_')}
    Field = lambda *a, **k: None

@dataclass
class BatterBowlerH2H:
    batter_name: str
    bowler_name: str
    bowling_style: str
    balls_faced: int
    runs_scored: int
    dismissals: int
    dot_balls: int = 0
    fours: int = 0
    sixes: int = 0
    strike_rate: float = 130.0
    dismissal_rate_per_ball: float = 0.05
    dot_ball_pct: float = 35.0
    tactical_advantage: str = 'Neutral'
    sample_size: int = 0
    shrinkage_weight: float = 1.0
    confidence_label: str = "PRIOR_ONLY"
    shrunk_strike_rate: float = 130.0
    shrunk_dismissal_rate: float = 0.045

    def model_dump(self) -> Dict[str, Any]:
        return asdict(self)

@dataclass
class DLSState:
    first_innings_overs: int = 20
    first_innings_runs: int = 180
    revised_overs_second_innings: int = 15
    wickets_lost_at_interruption: int = 2
    overs_completed_at_interruption: float = 6.0

    def model_dump(self) -> Dict[str, Any]:
        return asdict(self)


class PlayerBattlesMCPEngine:
    def __init__(self, matchups_db: Optional[List[Dict[str, Any]]] = None):
        self.matchups = matchups_db if matchups_db is not None else self._load_duckdb_matchups()

    def _load_duckdb_matchups(self) -> List[Dict[str, Any]]:
        """Legacy name-only snapshot cannot establish canonical identity or cutoff.

        Use the dated AWS matchup API with explicit canonical IDs for historical
        evidence. No fixed dossier, substring match, or fabricated fallback.
        """
        return []

    def get_venue_player_telemetry(self, venue_name: str = "") -> List[Dict[str, Any]]:
        """Legacy fixture-specific roster telemetry retired; use canonical venue evidence."""
        return []

    def query_h2h_battle(self, batter: str, bowler: str) -> Optional[BatterBowlerH2H]:
        """Queries head-to-head match-up details between specific batter and bowler from DuckDB."""
        b_low = batter.strip().casefold()
        bw_low = bowler.strip().casefold()

        # Check in preloaded matchups
        for m in self.matchups:
            if b_low and bw_low and b_low == m["batter"].strip().casefold() and bw_low == m["bowler"].strip().casefold():
                required = ("balls", "runs", "dismissals", "dots", "fours", "sixes")
                if any(type(m.get(k)) is not int or m[k] < 0 for k in required):
                    continue
                balls, runs, dism, dots = (m[k] for k in required[:4])
                if not balls or dism > balls or dots > balls:
                    continue
                sr = round((runs / max(1, balls)) * 100.0, 1)
                d_rate = round(dism / max(1, balls), 3)
                dot_pct = round((dots / max(1, balls)) * 100.0, 1)

                if dism >= 2 or d_rate >= 0.075 or sr < 110.0:
                    advantage = "Bowler Dominant (High Dismissal Risk)"
                elif sr >= 150.0 and dism == 0:
                    advantage = "Batter Dominant (Aggressive Boundary Upside)"
                else:
                    advantage = "Competitive Balance"

                from .bayesian_shrinkage import HierarchicalPlayerModel
                d_shrunk = HierarchicalPlayerModel.apply_shrinkage(
                    observed_events=dism, observed_balls=balls, prior_rate=0.045, prior_strength=40.0
                )
                conf_label = "HIGH" if balls >= 120 else ("MODERATE" if balls >= 40 else ("SHRUNK" if balls > 0 else "PRIOR_ONLY"))

                return BatterBowlerH2H(
                    batter_name=m["batter"],
                    bowler_name=m["bowler"],
                    bowling_style=m.get("style", "Unknown"),
                    balls_faced=balls,
                    runs_scored=runs,
                    dismissals=dism,
                    dot_balls=dots,
                    fours=m.get("fours", 0),
                    sixes=m.get("sixes", 0),
                    strike_rate=sr,
                    dismissal_rate_per_ball=d_rate,
                    dot_ball_pct=dot_pct,
                    tactical_advantage=advantage,
                    sample_size=balls,
                    shrinkage_weight=d_shrunk["shrinkage_weight"],
                    confidence_label=conf_label,
                    shrunk_strike_rate=round(130.0 * d_shrunk["shrinkage_weight"] + sr * (1.0 - d_shrunk["shrinkage_weight"]), 1),
                    shrunk_dismissal_rate=d_shrunk["posterior_rate"]
                )

        return None

    def compute_dls_target(
        self,
        first_innings_runs: int,
        first_innings_overs: int = 20,
        second_innings_overs: int = 15,
        interruption_wickets: int = 0
    ) -> Dict[str, Any]:
        """Duckworth-Lewis-Stern (DLS) Standard T20 Resource calculation.
        Uses standard ICC resource percentage curve approximations.
        """
        # Standard T20 resource percentages remaining at start of overs:
        # 20 overs = 100%, 15 overs = 82.0%, 12 overs = 69.5%, 10 overs = 60.5%, 5 overs = 34.0%
        resource_table = {
            20: 100.0, 19: 96.5, 18: 93.0, 17: 89.5, 16: 86.0,
            15: 82.0, 14: 78.0, 13: 74.0, 12: 69.5, 11: 65.0,
            10: 60.5, 9: 55.5, 8: 50.5, 7: 45.0, 6: 39.5,
            5: 34.0
        }

        r1 = resource_table.get(first_innings_overs, 100.0)
        r2 = resource_table.get(second_innings_overs, 82.0)

        # Wickets penalty on remaining resources
        wicket_discount = 1.0 - (interruption_wickets * 0.045)
        r2_effective = r2 * wicket_discount

        if r2_effective < r1:
            revised_target = math.floor(first_innings_runs * (r2_effective / r1)) + 1
        else:
            revised_target = math.floor(first_innings_runs + ((r2_effective - r1) * 2.2)) + 1

        par_score_per_over = round(revised_target / max(1, second_innings_overs), 2)

        return {
            "official_dls": False,
            "data_provenance": "FANTASY_REDUCED_OVERS_ADAPTATION",
            "verification": "Fantasy adaptation only — not for match adjudication",
            "first_innings_total": first_innings_runs,
            "first_innings_overs": first_innings_overs,
            "revised_second_innings_overs": second_innings_overs,
            "wickets_lost": interruption_wickets,
            "team_1_resources_pct": r1,
            "team_2_resources_pct": round(r2_effective, 1),
            "dls_revised_target": int(revised_target),
            "required_run_rate": par_score_per_over,
            "fantasy_impact": (
                "Overs shortened: Top-order batters and death bowlers gain massive fantasy equity "
                "relative to middle-order anchors."
            )
        }

    # =========================================================================
    # Model Context Protocol (MCP) Tool Declarations & Dispatcher
    # =========================================================================
    def get_mcp_tool_definitions(self) -> List[Dict[str, Any]]:
        """Returns standard MCP (Model Context Protocol) tool declarations."""
        return [
            {
                "name": "cricket_h2h_matchup",
                "description": "Returns detailed ball-by-ball head-to-head record between a batter and a bowler.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "batter": {"type": "string", "description": "Name of batsman"},
                        "bowler": {"type": "string", "description": "Name of bowler"}
                    },
                    "required": ["batter", "bowler"]
                }
            },
            {
                "name": "cricket_dls_calculator",
                "description": "Illustrative rain target estimate; not official or licensed DLS.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "first_innings_runs": {"type": "integer", "description": "Runs scored by Team 1"},
                        "first_innings_overs": {"type": "integer", "default": 20},
                        "second_innings_overs": {"type": "integer", "description": "Shortened overs for Team 2"},
                        "wickets_lost": {"type": "integer", "default": 0}
                    },
                    "required": ["first_innings_runs", "second_innings_overs"]
                }
            }
        ]

    def dispatch_mcp_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatches an MCP tool call and returns the structured result."""
        if name == "cricket_h2h_matchup":
            b = arguments.get("batter", "")
            bw = arguments.get("bowler", "")
            res = self.query_h2h_battle(b, bw)
            return res.model_dump() if res else {"status": "no_prior_h2h_balls", "batter": b, "bowler": bw}

        elif name == "cricket_dls_calculator":
            return self.compute_dls_target(
                first_innings_runs=arguments["first_innings_runs"],
                first_innings_overs=arguments.get("first_innings_overs", 20),
                second_innings_overs=arguments["second_innings_overs"],
                interruption_wickets=arguments.get("wickets_lost", 0)
            )

        return {"error": f"Unknown MCP tool: {name}"}

