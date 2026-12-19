"""
Match Intelligence Integration Module for DISHA 1.1.

Ties together all engine components:
- Player intelligence from Excel data
- Batter-bowler matchup engine
- Correlation engine
- Ownership/differential intelligence
- Joint Grand League optimization
- Monte Carlo simulation

Produces exactly one final Grand League XI + Captain/Vice-Captain.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import pandas as pd

from .cricket_law_engine import MatchFormat, get_law_engine
from .monte_carlo_simulator import get_simulator, MonteCarloSimulator
from .player_intelligence import get_player_intel_engine, PlayerIntelligenceEngine, MatchIntelligence
from .matchup_engine import get_matchup_engine, MatchupEngine
from .correlation_engine import get_correlation_engine, CorrelationEngine, CorrelationMatrix
from .ownership_engine import get_ownership_engine, OwnershipEngine, OwnershipField
from .gll_optimizer import get_gll_optimizer, JointGrandLeagueOptimizer, OptimizationResult


@dataclass
class DishaMatchResult:
    """Complete result for a DISHA 1.1 Grand League match."""
    match_id: str
    match_intelligence: MatchIntelligence
    ownership_field: Any
    correlation_matrix: Any
    optimization_result: Any
    simulation_summary: Dict[str, Any]

    @property
    def recommended_lineup(self) -> Any:
        return self.optimization_result.recommended_lineup

    @property
    def captain(self) -> Any:
        return self.optimization_result.recommended_lineup.captain_id

    @property
    def vice_captain(self) -> Any:
        return self.optimization_result.recommended_lineup.vice_captain_id


class DishaGrandLeagueEngine:
    """
    Complete Grand League intelligence engine for DISHA 1.1.

    Orchestrates all components:
    1. Player intelligence from Excel data
    2. Matchup intelligence (batter-bowler)
    3. Correlation matrix (22x22)
    4. Ownership/differential intelligence
    5. Monte Carlo simulation
    6. Joint optimization (CP-SAT + SAA)
    7. Final single XI output

    Produces exactly one Grand League XI + Captain/Vice-Captain.
    """

    def __init__(self, seed: Optional[int] = None):
        import random
        self.rng = random.Random(seed)
        self.player_engine = get_player_intel_engine(seed)
        self.matchup_engine = get_matchup_engine()
        self.correlation_engine = get_correlation_engine(seed)
        self.ownership_engine = get_ownership_engine(seed)
        self.gll_optimizer = get_gll_optimizer(seed)
        self.simulator = get_simulator(seed)
        self.law_engine = get_law_engine()

    def process_match(
        self,
        excel_path: str,
        match_id: str,
        team_a: str,
        team_b: str,
        format: str = "T20",
        venue: str = "Unknown",
        toss_winner: Optional[str] = None,
        toss_decision: Optional[str] = None,
        xi_confirmed: bool = False,
        confirmed_xi: Optional[Dict[str, List[str]]] = None,
        credit_cap: float = 84.0,
        num_simulations: int = 50000,
        num_candidates: int = 100,
        total_entries: int = 90000,
    ) -> DishaMatchResult:
        """The spreadsheet-only orchestration cannot establish sourced scoring inputs."""
        raise ValueError("Legacy Excel match engine retired; use the evidence-bound matchday and joint lineup API")

    def _build_simulation_summary(
        self,
        sim_results: List[Any],
        match_intel: Any,
    ) -> Dict[str, Any]:
        """Build summary of Monte Carlo simulation results."""
        if not sim_results:
            return {
                'num_simulations': 0,
                'average_first_innings_score': 0.0,
                'average_second_innings_score': 0.0,
                'average_wickets_per_innings': 0.0,
                'team_a_win_probability': None,
                'team_b_win_probability': None,
                'tie_probability': 0.0,
            }

        first_scores = [r.first_innings_score for r in sim_results if r.first_innings_score is not None]
        second_scores = [r.second_innings_score for r in sim_results if r.second_innings_score is not None]

        team_a_wins = sum(1 for r in sim_results if r.winner == match_intel.team_a)
        team_b_wins = sum(1 for r in sim_results if r.winner == match_intel.team_b)
        ties = sum(1 for r in sim_results if r.winner is None)

        total = len(sim_results)

        return {
            'num_simulations': total,
            'average_first_innings_score': round(sum(first_scores) / len(first_scores), 1) if first_scores else 0.0,
            'average_second_innings_score': round(sum(second_scores) / len(second_scores), 1) if second_scores else 0.0,
            'average_wickets_per_innings': round(sum(sum(i['wickets'] for i in r.innings_results) for r in sim_results) / sum(len(r.innings_results) for r in sim_results), 1) if any(r.innings_results for r in sim_results) else None,
            'team_a_win_probability': round(team_a_wins / total, 3) if total else 0.5,
            'team_b_win_probability': round(team_b_wins / total, 3) if total else 0.5,
            'tie_probability': round(ties / total, 3) if total else 0.0,
        }


# Module-level engine
_disha_engine: Optional[DishaGrandLeagueEngine] = None


def get_disha_engine(seed: Optional[int] = None) -> DishaGrandLeagueEngine:
    global _disha_engine
    if _disha_engine is None or seed is not None:
        _disha_engine = DishaGrandLeagueEngine(seed=seed)
    return _disha_engine
