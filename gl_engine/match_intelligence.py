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
        """
        Complete Grand League optimization pipeline.

        Steps:
        1. Load player data from Excel
        2. Build player intelligence
        3. Build matchup intelligence
        4. Build correlation matrix
        5. Run Monte Carlo simulations
        6. Build ownership field
        7. Run joint optimization (CP-SAT + SAA)
        8. Return single recommended XI + C/VC

        Returns:
            DishaMatchResult with the single recommended lineup
        """
        # Step 1: Load player data
        df = self.player_engine.load_excel_data(excel_path)

        # Step 2: Build match intelligence (player profiles)
        match_intel = self.player_engine.build_player_intelligence(
            df=df,
            match_id=match_id,
            team_a=team_a,
            team_b=team_b,
            format=format,
            venue=venue,
            toss_winner=toss_winner,
            toss_decision=toss_decision,
            xi_confirmed=xi_confirmed,
            confirmed_xi=confirmed_xi,
        )

        # Step 3: Build matchup intelligence
        players_a = [p for p in match_intel.players.values() if p.team == team_a]
        players_b = [p for p in match_intel.players.values() if p.team == team_b]

        # Convert to matchup engine format
        players_a_dict = [
            {'id': p.player_id, 'name': p.player_name, 'team': p.team, 'role': p.role,
             'batting_order_projected': p.expected_batting_position,
             'expected_balls_faced': p.expected_balls_faced,
             'probability_of_batting': p.probability_of_batting,
             'expected_overs': p.expected_overs,
             'probability_of_bowling': p.probability_of_bowling,
             'projected_ownership': p.projected_ownership}
            for p in players_a
        ]
        players_b_dict = [
            {'id': p.player_id, 'name': p.player_name, 'team': p.team, 'role': p.role,
             'batting_order_projected': p.expected_batting_position,
             'expected_balls_faced': p.expected_balls_faced,
             'probability_of_batting': p.probability_of_batting,
             'expected_overs': p.expected_overs,
             'probability_of_bowling': p.probability_of_bowling,
             'projected_ownership': p.projected_ownership,
             'bowling_style': p.bowling_style or 'Unknown'}
            for p in players_b
        ]

        # Build historical matchups (empty for now - would come from historical data)
        historical_matchups = []

        matchup_result = self.matchup_engine.build_matchups(
            players_a_dict, players_b_dict, historical_matchups, format
        )

        # Update match intelligence with matchup data
        for pid, mu_data in matchup_result['batter_matchups'].items():
            if pid in match_intel.players:
                match_intel.players[pid].batter_matchups = {
                    bid: {
                        'shrunk_strike_rate': ms.shrunk_strike_rate,
                        'shrunk_dismissal_rate': ms.shrunk_dismissal_rate,
                        'dismissal_probability_per_ball': ms.dismissal_probability_per_ball,
                        'expected_balls_if_faced': ms.expected_balls_if_faced,
                        'tactical_advantage': ms.tactical_advantage,
                        'batter_advantage_score': ms.batter_advantage_score,
                        'dismissal_risk': ms.dismissal_risk,
                        'sample_size': ms.sample_size,
                        'confidence_label': ms.confidence_label,
                    }
                    for bid, ms in mu_data.items()
                }

        for pid, mu_data in matchup_result['bowler_matchups'].items():
            if pid in match_intel.players:
                match_intel.players[pid].bowler_matchups = {
                    bid: {
                        'shrunk_strike_rate': ms.shrunk_strike_rate,
                        'shrunk_dismissal_rate': ms.shrunk_dismissal_rate,
                        'dismissal_probability_per_ball': ms.dismissal_probability_per_ball,
                        'expected_balls_if_faced': ms.expected_balls_if_faced,
                        'tactical_advantage': ms.tactical_advantage,
                        'batter_advantage_score': ms.batter_advantage_score,
                        'dismissal_risk': ms.dismissal_risk,
                        'sample_size': ms.sample_size,
                        'confidence_label': ms.confidence_label,
                    }
                    for bid, ms in mu_data.items()
                }

        match_intel.matchup_matrix = matchup_result

        # Step 4: Build correlation matrix
        corr_engine = self.correlation_engine
        corr_matrix = corr_engine.build_correlation_matrix(match_intel, matchup_result)

        # Step 5: Run Monte Carlo simulations
        # Create initial match state
        law_engine = self.law_engine
        initial_state = law_engine.create_initial_state(
            batting_team=team_a,
            bowling_team=team_b,
            batters=[p.player_id for p in players_a if p.role in ('BAT', 'WK', 'AR')],
            bowlers=[p.player_id for p in players_b if p.role in ('BOWL', 'AR')],
        )

        # Convert player intelligence to Player objects for simulator
        sim_players = self.player_engine.create_player_objects(match_intel)

        # Run simulations
        sim_results = self.simulator.simulate_multiple(
            match_state=initial_state,
            players=sim_players,
            num_simulations=num_simulations,
            matchup_data=matchup_result,
            pitch_factor=match_intel.players[list(match_intel.players.keys())[0]].pitch_suitability if match_intel.players else 1.0,
            weather_factor=match_intel.players[list(match_intel.players.keys())[0]].weather_suitability if match_intel.players else 1.0,
        )

        # Build simulation summary
        sim_summary = self._build_simulation_summary(sim_results, match_intel)

        # Step 6: Build ownership field
        ownership_field = self.ownership_engine.build_ownership_field(
            match_intel, sim_results, total_entries
        )

        # Step 7: Run joint optimization
        opt_result = self.gll_optimizer.optimize(
            match_intelligence=match_intel,
            ownership_field=ownership_field,
            correlation_matrix=corr_matrix,
            simulation_results=sim_results,
            credit_cap=credit_cap,
            num_candidates=num_candidates,
            num_final_evaluations=20,
        )

        return DishaMatchResult(
            match_id=match_id,
            match_intelligence=match_intel,
            ownership_field=ownership_field,
            correlation_matrix=corr_matrix,
            optimization_result=opt_result,
            simulation_summary=sim_summary,
        )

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
