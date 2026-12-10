"""
Ball-by-Ball Monte Carlo Simulator for DISHA 1.1 Grand League Engine.

Simulates complete cricket match trajectories using calibrated probabilistic models.
All 22 players are simulated simultaneously through joint match state transitions,
preserving correlations between players (partnerships, bowling quotas, wickets).

Version: 1.0.0
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

import numpy as np

from .cricket_law_engine import (
    MatchState, DeliveryOutcome, DeliveryResult, ExtraType, DismissalType,
    MatchFormat, FormatRules, get_law_engine, T20_RULES, ODI_RULES,
)
from .models import Player, RoleType


MONTE_CARLO_VERSION = "1.0.0"


class DeliveryOutcomeModel:
    """
    Probabilistic model for delivery outcomes based on batter, bowler,
    pitch conditions, match state, and matchup intelligence.
    """

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.version = MONTE_CARLO_VERSION

    def _sigmoid(self, x: float) -> float:
        """Sigmoid function for probability mapping."""
        if x >= 0:
            return 1.0 / (1.0 + math.exp(-x))
        else:
            return math.exp(x) / (1.0 + math.exp(x))

    def _clip_prob(self, p: float) -> float:
        """Clip probability to valid range."""
        return max(0.001, min(0.999, p))

    def get_delivery_probabilities(
        self,
        batter: Player,
        bowler: Player,
        match_state: MatchState,
        matchup_data: Optional[Dict[str, Any]] = None,
        pitch_factor: float = 1.0,
        weather_factor: float = 1.0,
        pressure_factor: float = 1.0,
    ) -> Dict[DeliveryResult, float]:
        """
        Calculate probability distribution over delivery outcomes.

        Uses batter strike rate, bowler economy, matchup history,
        pitch/weather adjustments, and match state pressure.
        """
        # Base probabilities for T20 (calibrated from historical data)
        base_probs = {
            DeliveryResult.DOT: 0.45,
            DeliveryResult.ONE: 0.25,
            DeliveryResult.TWO: 0.08,
            DeliveryResult.THREE: 0.01,
            DeliveryResult.FOUR: 0.10,
            DeliveryResult.SIX: 0.05,
            DeliveryResult.WICKET: 0.06,
        }

        # Batter factors
        batter_sr = getattr(batter, 'strike_rate', 130.0) or 130.0
        sr_factor = batter_sr / 130.0  # Normalize to league average

        # Bowler factors
        bowler_econ = getattr(bowler, 'economy', 8.0) or 8.0
        econ_factor = 8.0 / max(bowler_econ, 5.0)  # Lower econ = better bowler

        # Matchup adjustment
        matchup_factor = 1.0
        if matchup_data:
            balls_faced = matchup_data.get('balls_faced', 0)
            if balls_faced >= 10:
                matchup_sr = matchup_data.get('strike_rate', batter_sr)
                matchup_factor = matchup_sr / 130.0
            dismissal_rate = matchup_data.get('dismissal_rate', 0.0)
            wicket_factor = 1.0 + dismissal_rate * 2.0  # Higher dismissal rate = more wickets
        else:
            wicket_factor = 1.0

        # Phase factor
        phase = match_state.phase
        phase_multipliers = {
            'powerplay': {'dot': 0.9, 'four': 1.3, 'six': 1.4, 'wicket': 1.1},
            'middle': {'dot': 1.05, 'four': 0.95, 'six': 0.9, 'wicket': 0.95},
            'death': {'dot': 0.85, 'four': 1.2, 'six': 1.3, 'wicket': 1.15},
        }
        pm = phase_multipliers.get(phase, phase_multipliers['middle'])

        # Calculate adjusted probabilities
        probs = {}
        probs[DeliveryResult.DOT] = base_probs[DeliveryResult.DOT] * pm['dot'] / sr_factor * econ_factor
        probs[DeliveryResult.ONE] = base_probs[DeliveryResult.ONE] * sr_factor * econ_factor
        probs[DeliveryResult.TWO] = base_probs[DeliveryResult.TWO] * sr_factor * econ_factor
        probs[DeliveryResult.THREE] = base_probs[DeliveryResult.THREE]
        probs[DeliveryResult.FOUR] = base_probs[DeliveryResult.FOUR] * pm['four'] * sr_factor * econ_factor
        probs[DeliveryResult.SIX] = base_probs[DeliveryResult.SIX] * pm['six'] * sr_factor * econ_factor
        probs[DeliveryResult.WICKET] = base_probs[DeliveryResult.WICKET] * pm['wicket'] * wicket_factor / sr_factor * (1.0 / econ_factor)

        # Apply pitch and weather
        probs[DeliveryResult.DOT] *= pitch_factor
        probs[DeliveryResult.FOUR] /= pitch_factor
        probs[DeliveryResult.SIX] /= pitch_factor
        probs[DeliveryResult.WICKET] *= weather_factor

        # Normalize
        total = sum(probs.values())
        if total > 0:
            probs = {k: v / total for k, v in probs.items()}
        else:
            probs = base_probs.copy()

        return probs

    def sample_delivery(
        self,
        probs: Dict[DeliveryResult, float],
    ) -> DeliveryResult:
        """Sample a delivery outcome from probability distribution."""
        outcomes = list(probs.keys())
        weights = list(probs.values())
        return self.rng.choices(outcomes, weights=weights, k=1)[0]

    def sample_wicket_type(self) -> DismissalType:
        """Sample dismissal type based on historical distribution."""
        types = [
            (DismissalType.CAUGHT, 0.45),
            (DismissalType.BOWLED, 0.20),
            (DismissalType.LBW, 0.15),
            (DismissalType.RUN_OUT, 0.10),
            (DismissalType.CAUGHT_AND_BOWLED, 0.05),
            (DismissalType.STUMPED, 0.03),
            (DismissalType.HIT_WICKET, 0.01),
            (DismissalType.OBSTRUCTING_THE_FIELD, 0.005),
            (DismissalType.RETIRED_OUT, 0.005),
        ]
        outcome_types = [t for t, _ in types]
        weights = [w for _, w in types]
        return self.rng.choices(outcome_types, weights=weights, k=1)[0]

    def sample_runs_from_wicket(self) -> int:
        """Wicket deliveries typically have 0 runs for the batter."""
        return 0


@dataclass
class MatchSimulationResult:
    """Complete result of a simulated match."""
    match_id: str
    simulation_id: str
    format: MatchFormat
    innings_results: List[Dict[str, Any]]
    player_stats: Dict[str, Dict[str, Any]]
    team_scores: Dict[str, int]
    team_wickets: Dict[str, int]
    winner: Optional[str]
    result_margin: Optional[str]
    total_deliveries: int
    match_duration_overs: float
    random_seed: int
    simulated_at: str

    @property
    def first_innings_score(self) -> Optional[int]:
        if self.innings_results:
            return self.innings_results[0].get('total_runs')
        return None

    @property
    def second_innings_score(self) -> Optional[int]:
        if len(self.innings_results) > 1:
            return self.innings_results[1].get('total_runs')
        return None


@dataclass
class PlayerFantasyResult:
    """Fantasy result for a single player in one simulation."""
    player_id: str
    player_name: str
    team: str
    role: str
    fantasy_points: float
    batting_runs: int
    batting_balls: int
    batting_fours: int
    batting_sixes: int
    batting_dismissed: bool
    bowling_wickets: int
    bowling_runs_conceded: int
    bowling_overs: float
    fielding_catches: int
    fielding_stumpings: int
    fielding_run_outs: int
    captain_multiplier: float = 1.0
    vice_captain_multiplier: float = 1.0


class MonteCarloSimulator:
    """
    Ball-by-ball Monte Carlo cricket match simulator.

    Simulates complete match trajectories preserving all player correlations
    through joint match state transitions.
    """

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)
        self.delivery_model = DeliveryOutcomeModel(seed)
        self.version = MONTE_CARLO_VERSION
        self.law_engine = get_law_engine()

    def simulate_match(
        self,
        match_state: MatchState,
        players: List[Player],
        matchup_data: Optional[Dict[str, Any]] = None,
        pitch_factor: float = 1.0,
        weather_factor: float = 1.0,
        fantasy_scoring: Optional[Dict[str, float]] = None,
    ) -> MatchSimulationResult:
        """
        Simulate a complete match from current state to completion.

        Both innings are simulated jointly, preserving player correlations
        through shared match state.
        """
        simulation_id = f"sim_{self.rng.randint(0, 999999)}"
        innings_results = []

        # Simulate first innings
        first_innings = self._simulate_innings(
            match_state, players, matchup_data,
            pitch_factor, weather_factor, fantasy_scoring,
            innings_num=1,
        )
        innings_results.append(first_innings)

        # Set target for second innings
        target = first_innings.get('total_runs', 0) + 1

        # Simulate second innings (swap teams)
        second_state = MatchState(
            format=match_state.format,
            rules=match_state.rules,
            innings=2,
            batting_team=match_state.bowling_team,
            bowling_team=match_state.batting_team,
            striker="",
            non_striker="",
            current_bowler="",
            target=target,
            free_hit=False,
        )

        # Initialize second innings batters and bowlers
        second_batters = [p.id for p in players if p.team == match_state.bowling_team and p.role in ('BAT', 'WK', 'AR')]
        second_bowlers = [p.id for p in players if p.team == match_state.batting_team and p.role in ('BOWL', 'AR')]

        if second_batters:
            second_state.striker = second_batters[0]
            second_batters_remaining = second_batters[1:]
        else:
            second_batters_remaining = []

        for bowler in second_bowlers:
            second_state.bowler_state[bowler] = {
                "overs": 0, "balls": 0, "maidens": 0,
                "runs": 0, "wickets": 0, "wides": 0, "no_balls": 0,
            }
        for batter in second_batters:
            second_state.batter_state[batter] = {
                "runs": 0, "balls": 0, "fours": 0, "sixes": 0,
                "dismissed": False, "dismissal_type": None, "dismissal_by": None,
            }

        second_innings = self._simulate_innings(
            second_state, players, matchup_data,
            pitch_factor, weather_factor, fantasy_scoring,
            innings_num=2,
        )
        innings_results.append(second_innings)

        # Determine winner
        first_score = first_innings.get('total_runs', 0)
        second_score = second_innings.get('total_runs', 0)

        winner = None
        result_margin = None
        if second_score > first_score:
            winner = match_state.bowling_team  # Team batting second wins
            result_margin = f"{match_state.rules.max_wickets - second_innings.get('wickets', 0)} wickets"
        elif second_score < first_score:
            winner = match_state.batting_team  # Team batting first wins
            result_margin = f"{first_score - second_score} runs"
        else:
            winner = None
            result_margin = "Tie"

        # Aggregate player stats
        player_stats = {}
        for p in players:
            p_stats = {
                'fantasy_points': 0.0,
                'batting_runs': 0,
                'batting_balls': 0,
                'batting_fours': 0,
                'batting_sixes': 0,
                'batting_dismissed': False,
                'bowling_wickets': 0,
                'bowling_runs_conceded': 0,
                'bowling_overs': 0.0,
                'fielding_catches': 0,
                'fielding_stumpings': 0,
                'fielding_run_outs': 0,
            }

            # Find player in first innings
            for inn_result in innings_results:
                for p_stat in inn_result.get('player_stats', []):
                    if p_stat.get('player_id') == p.id:
                        p_stats['fantasy_points'] += p_stat.get('fantasy_points', 0.0)
                        p_stats['batting_runs'] += p_stat.get('batting_runs', 0)
                        p_stats['batting_balls'] += p_stat.get('batting_balls', 0)
                        p_stats['batting_fours'] += p_stat.get('batting_fours', 0)
                        p_stats['batting_sixes'] += p_stat.get('batting_sixes', 0)
                        if p_stat.get('batting_dismissed'):
                            p_stats['batting_dismissed'] = True
                        p_stats['bowling_wickets'] += p_stat.get('bowling_wickets', 0)
                        p_stats['bowling_runs_conceded'] += p_stat.get('bowling_runs_conceded', 0)
                        p_stats['bowling_overs'] += p_stat.get('bowling_overs', 0.0)
                        p_stats['fielding_catches'] += p_stat.get('fielding_catches', 0)
                        p_stats['fielding_stumpings'] += p_stat.get('fielding_stumpings', 0)
                        p_stats['fielding_run_outs'] += p_stat.get('fielding_run_outs', 0)

            player_stats[p.id] = p_stats

        total_deliveries = first_innings.get('total_deliveries', 0) + second_innings.get('total_deliveries', 0)
        match_duration = first_innings.get('overs_completed', 0) + second_innings.get('overs_completed', 0)

        return MatchSimulationResult(
            match_id=match_state.batting_team + "_vs_" + match_state.bowling_team,
            simulation_id=simulation_id,
            format=match_state.format,
            innings_results=innings_results,
            player_stats=player_stats,
            team_scores={match_state.batting_team: first_score, match_state.bowling_team: second_score},
            team_wickets={match_state.batting_team: first_innings.get('wickets', 0), match_state.bowling_team: second_innings.get('wickets', 0)},
            winner=winner,
            result_margin=result_margin,
            total_deliveries=total_deliveries,
            match_duration_overs=round(match_duration, 2),
            random_seed=self.rng.randint(0, 999999),
            simulated_at=datetime.now(timezone.utc).isoformat(),
        )

    def _simulate_innings(
        self,
        state: MatchState,
        players: List[Player],
        matchup_data: Optional[Dict[str, Any]],
        pitch_factor: float,
        weather_factor: float,
        fantasy_scoring: Optional[Dict[str, float]],
        innings_num: int,
    ) -> Dict[str, Any]:
        """Simulate a single innings ball-by-ball."""
        player_map = {p.id: p for p in players}

        # Set initial batters
        batters_in_innings = [p.id for p in players if p.team == state.batting_team and p.role in ('BAT', 'WK', 'AR')]
        if not batters_in_innings:
            return {'total_runs': 0, 'wickets': 0, 'overs_completed': 0.0, 'total_deliveries': 0, 'player_stats': []}

        state.striker = batters_in_innings[0]
        state.non_striker = batters_in_innings[1] if len(batters_in_innings) > 1 else batters_in_innings[0]
        batter_queue = batters_in_innings[2:] if len(batters_in_innings) > 2 else []

        # Get bowlers for this innings
        bowlers_in_innings = [p.id for p in players if p.team == state.bowling_team and p.role in ('BOWL', 'AR')]
        if not bowlers_in_innings:
            return {'total_runs': 0, 'wickets': 0, 'overs_completed': 0.0, 'total_deliveries': 0, 'player_stats': []}

        # Track delivery count
        delivery_number = 0
        current_bowler_idx = self.rng.randint(0, len(bowlers_in_innings) - 1)

        # Player accumulation stats
        player_accum = {p.id: {
            'batting_runs': 0, 'batting_balls': 0, 'batting_fours': 0, 'batting_sixes': 0,
            'batting_dismissed': False, 'bowling_wickets': 0, 'bowling_runs': 0,
            'bowling_balls': 0, 'fielding_catches': 0, 'fielding_stumpings': 0,
            'fielding_run_outs': 0,
        } for p in players if p.team == state.batting_team or p.team == state.bowling_team}

        while not state.is_innings_complete:
            # Select bowler
            eligible_bowlers = state.get_eligible_bowlers(bowlers_in_innings)
            if not eligible_bowlers:
                # No eligible bowlers - innings ends
                state.is_innings_complete = True
                break

            # Weight bowler selection by economy (better bowlers more likely in death)
            bowler_weights = []
            for b in eligible_bowlers:
                b_player = player_map.get(b)
                if b_player:
                    econ = getattr(b_player, 'economy', 8.0) or 8.0
                    weight = 1.0 / max(econ, 5.0)  # Better bowler = higher weight
                else:
                    weight = 1.0
                bowler_weights.append(weight)

            total_weight = sum(bowler_weights)
            if total_weight > 0:
                probs = [w / total_weight for w in bowler_weights]
                current_bowler = self.rng.choices(eligible_bowlers, weights=probs, k=1)[0]
            else:
                current_bowler = eligible_bowlers[0]

            state.current_bowler = current_bowler

            # Select batter (striker)
            batter_id = state.striker
            batter_player = player_map.get(batter_id)
            bowler_player = player_map.get(current_bowler)

            if not batter_player:
                # No valid batter - try next available
                available = state.get_available_batters([p.id for p in players if p.team == state.batting_team])
                if not available:
                    state.is_innings_complete = True
                    break
                state.striker = available[0]
                batter_id = state.striker
                batter_player = player_map.get(batter_id)

            # Get matchup data
            mu_key = f"{batter_id}_{current_bowler}"
            mu_data = matchup_data.get(mu_key) if matchup_data else None

            # Pressure factor based on match state
            pressure_factor = 1.0
            if state.required_run_rate > 10:
                pressure_factor = 1.2  # Higher pressure = more wickets
            elif state.required_run_rate < 6:
                pressure_factor = 0.9

            # Get delivery probabilities
            probs = self.delivery_model.get_delivery_probabilities(
                batter_player, bowler_player, state,
                matchup_data=mu_data,
                pitch_factor=pitch_factor,
                weather_factor=weather_factor,
                pressure_factor=pressure_factor,
            )

            # Sample outcome
            result = self.delivery_model.sample_delivery(probs)
            delivery_number += 1

            # Calculate runs
            runs_scored = 0
            extras = 0
            is_wide = False
            is_no_ball = False
            is_bye = False
            is_leg_bye = False
            is_wicket = False
            dismissal_type = None
            dismissed_batter = None
            fielder = None
            strike_rotated = False
            next_free_hit = False

            if result == DeliveryResult.WICKET:
                is_wicket = True
                runs_scored = 0
                dismissed_batter = batter_id
                dismissal_type = self.delivery_model.sample_wicket_type()
                # Fielder is random fielder (not bowler for caught_and_bowled)
                fielders = [p.id for p in players if p.id not in (batter_id, current_bowler)]
                if fielders:
                    fielder = self.rng.choice(fielders)
                strike_rotated = False  # New batter comes in
            elif result == DeliveryResult.DOT:
                runs_scored = 0
                strike_rotated = False
            elif result == DeliveryResult.ONE:
                runs_scored = 1
                strike_rotated = True
            elif result == DeliveryResult.TWO:
                runs_scored = 2
                strike_rotated = False
            elif result == DeliveryResult.THREE:
                runs_scored = 3
                strike_rotated = True
            elif result == DeliveryResult.FOUR:
                runs_scored = 4
                strike_rotated = False
            elif result == DeliveryResult.SIX:
                runs_scored = 6
                strike_rotated = False

            # Create delivery outcome
            outcome = DeliveryOutcome(
                delivery_number=delivery_number,
                over_number=state.over_number,
                ball_in_over=state.ball_in_over,
                batter=batter_id,
                bowler=current_bowler,
                non_striker=state.non_striker,
                result=result,
                runs_scored=runs_scored,
                extras=extras,
                is_wide=is_wide,
                is_no_ball=is_no_ball,
                is_bye=is_bye,
                is_leg_bye=is_leg_bye,
                is_wicket=is_wicket,
                dismissal_type=dismissal_type,
                dismissed_batter=dismissed_batter,
                fielder=fielder,
                free_hit=state.free_hit,
                next_free_hit=next_free_hit,
                strike_rotated=strike_rotated,
            )

            # Apply delivery
            state = self.law_engine.apply_delivery(state, outcome)

            # Update player accumulation
            if batter_id in player_accum:
                if not outcome.is_wide and not outcome.is_no_ball:
                    player_accum[batter_id]['batting_balls'] += 1
                player_accum[batter_id]['batting_runs'] += runs_scored
                if result == DeliveryResult.FOUR:
                    player_accum[batter_id]['batting_fours'] += 1
                if result == DeliveryResult.SIX:
                    player_accum[batter_id]['batting_sixes'] += 1
                if is_wicket:
                    player_accum[batter_id]['batting_dismissed'] = True

            if current_bowler in player_accum:
                if not outcome.is_wide and not outcome.is_no_ball:
                    player_accum[current_bowler]['bowling_balls'] += 1
                player_accum[current_bowler]['bowling_runs'] += runs_scored
                if is_wicket and dismissal_type not in (DismissalType.RUN_OUT, DismissalType.OBSTRUCTING_THE_FIELD):
                    player_accum[current_bowler]['bowling_wickets'] += 1

            # Fielding credit
            if is_wicket and fielder and fielder in player_accum:
                if dismissal_type == DismissalType.CAUGHT:
                    player_accum[fielder]['fielding_catches'] += 1
                elif dismissal_type == DismissalType.STUMPED:
                    player_accum[fielder]['fielding_stumpings'] += 1
                elif dismissal_type == DismissalType.RUN_OUT:
                    player_accum[fielder]['fielding_run_outs'] += 1

            # Rotate strike
            if strike_rotated:
                state.striker, state.non_striker = state.non_striker, state.striker

        # Compile innings results
        total_runs = state.runs
        total_wickets = state.wickets
        total_deliveries = state.legal_balls
        overs_completed = state.overs_completed

        player_stats_list = []
        for p_id, accum in player_accum.items():
            p = player_map.get(p_id)
            if not p:
                continue

            # Calculate fantasy points
            fp = self._calculate_fantasy_points(
                accum, p, fantasy_scoring or {}
            )

            player_stats_list.append({
                'player_id': p_id,
                'player_name': p.name,
                'team': p.team,
                'role': p.role,
                'fantasy_points': fp,
                'batting_runs': accum['batting_runs'],
                'batting_balls': accum['batting_balls'],
                'batting_fours': accum['batting_fours'],
                'batting_sixes': accum['batting_sixes'],
                'batting_dismissed': accum['batting_dismissed'],
                'bowling_wickets': accum['bowling_wickets'],
                'bowling_runs_conceded': accum['bowling_runs'],
                'bowling_overs': round(accum['bowling_balls'] / 6.0, 2),
                'fielding_catches': accum['fielding_catches'],
                'fielding_stumpings': accum['fielding_stumpings'],
                'fielding_run_outs': accum['fielding_run_outs'],
            })

        return {
            'innings_num': innings_num,
            'total_runs': total_runs,
            'wickets': total_wickets,
            'overs_completed': round(overs_completed, 2),
            'total_deliveries': total_deliveries,
            'batting_team': state.batting_team,
            'bowling_team': state.bowling_team,
            'player_stats': player_stats_list,
        }

    def _calculate_fantasy_points(
        self,
        accum: Dict[str, Any],
        player: Player,
        scoring: Dict[str, float],
    ) -> float:
        """Calculate fantasy points from simulation accumulation."""
        # Default Dream11-style scoring
        fp = 0.0

        # Batting
        fp += accum['batting_runs'] * scoring.get('run', 1.0)
        fp += accum['batting_fours'] * scoring.get('boundary_bonus', 1.0)
        fp += accum['batting_sixes'] * scoring.get('six_bonus', 2.0)

        # Milestones
        if accum['batting_runs'] >= 100:
            fp += scoring.get('century_bonus', 16.0)
        elif accum['batting_runs'] >= 50:
            fp += scoring.get('half_century_bonus', 8.0)

        # Duck
        if accum['batting_dismissed'] and accum['batting_runs'] == 0:
            fp += scoring.get('duck_penalty', -2.0)

        # Bowling
        fp += accum['bowling_wickets'] * scoring.get('wicket', 25.0)

        if accum['bowling_wickets'] >= 5:
            fp += scoring.get('five_wicket_bonus', 16.0)
        elif accum['bowling_wickets'] >= 4:
            fp += scoring.get('four_wicket_bonus', 8.0)

        # Fielding
        fp += accum['fielding_catches'] * scoring.get('catch', 8.0)
        fp += accum['fielding_stumpings'] * scoring.get('stumping', 12.0)
        fp += accum['fielding_run_outs'] * scoring.get('run_out_direct', 12.0)

        return round(fp, 2)

    def simulate_multiple(
        self,
        match_state: MatchState,
        players: List[Player],
        num_simulations: int = 50000,
        matchup_data: Optional[Dict[str, Any]] = None,
        pitch_factor: float = 1.0,
        weather_factor: float = 1.0,
        fantasy_scoring: Optional[Dict[str, float]] = None,
    ) -> List[MatchSimulationResult]:
        """
        Run multiple Monte Carlo simulations.

        Uses common random numbers where possible for variance reduction.
        """
        results = []
        base_seed = self.rng.randint(0, 999999999)

        for i in range(num_simulations):
            # Create a new simulator with derived seed for each simulation
            sim_seed = base_seed + i
            sim = MonteCarloSimulator(seed=sim_seed)
            result = sim.simulate_match(
                match_state, players, matchup_data,
                pitch_factor, weather_factor, fantasy_scoring,
            )
            results.append(result)

        return results


# Module-level simulator instance
_simulator: Optional[MonteCarloSimulator] = None


def get_simulator(seed: Optional[int] = None) -> MonteCarloSimulator:
    global _simulator
    if _simulator is None or seed is not None:
        _simulator = MonteCarloSimulator(seed=seed)
    return _simulator
