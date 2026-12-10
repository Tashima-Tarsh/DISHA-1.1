"""
Batter-Bowler Matchup Engine for DISHA 1.1 Grand League.

Implements hierarchical Bayesian shrinkage for sparse matchup samples,
encounter probability estimation, and dismissal hazard modeling.

Adjusted dismissal probability = (n × observed + k × prior) / (n + k)

Survival probability = product of (1 - ht) over deliveries.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple


@dataclass
class MatchupRecord:
    """Raw historical matchup record."""
    batter_id: str
    batter_name: str
    bowler_id: str
    bowler_name: str
    balls_faced: int
    runs_scored: int
    dismissals: int
    dots: int
    fours: int
    sixes: int
    bowling_style: str
    match_format: str
    venue: Optional[str] = None
    date: Optional[str] = None


@dataclass
class ShrunkenMatchupStats:
    """Shrunken matchup statistics after empirical Bayes adjustment."""
    batter_id: str
    batter_name: str
    bowler_id: str
    bowler_name: str
    bowling_style: str
    balls_faced: int
    runs_scored: int
    dismissals: int
    dot_balls: int
    fours: int
    sixes: int

    # Raw statistics
    raw_strike_rate: float
    raw_dismissal_rate: float  # dismissals / balls
    raw_dot_rate: float

    # Shrunken statistics (empirical Bayes)
    shrunk_strike_rate: float
    shrunk_dismissal_rate: float
    shrunk_dot_rate: float

    # Confidence
    sample_size: int
    confidence_label: str  # 'HIGH', 'MEDIUM', 'LOW', 'PRIOR_ONLY'
    shrinkage_factor: float  # 0 = fully prior, 1 = fully observed

    # Derived
    expected_balls_if_faced: float
    dismissal_probability_per_ball: float
    boundary_probability_per_ball: float
    six_probability_per_ball: float

    # Tactical
    tactical_advantage: str  # 'Batter Dominant', 'Bowler Dominant', 'Neutral'
    batter_advantage_score: float  # Positive = batter favored
    dismissal_risk: float  # 0-1


@dataclass
class EncounterProbability:
    """Probability that batter and bowler will face each other."""
    batter_id: str
    bowler_id: str
    encounter_probability: float  # 0-1
    expected_deliveries: float
    confidence: float
    reasoning: str


class MatchupShrinkageEngine:
    """
    Empirical Bayes shrinkage for batter-bowler matchup statistics.

    When sample size is small, shrinks toward broader priors based on
    batting handedness, bowling style, format, and player ability.
    """

    def __init__(self, prior_strength: float = 20.0):
        """
        Args:
            prior_strength: k value in shrinkage formula. Higher = more prior weight.
        """
        self.prior_strength = prior_strength

    def shrink_matchup(
        self,
        record: MatchupRecord,
        prior_strike_rate: float = 130.0,
        prior_dismissal_rate: float = 0.08,
        prior_dot_rate: float = 0.45,
    ) -> ShrunkenMatchupStats:
        """
        Apply empirical Bayes shrinkage to matchup statistics.

        Formula: shrunk = (n * observed + k * prior) / (n + k)
        """
        n = record.balls_faced
        k = self.prior_strength
        shrinkage = n / (n + k) if n + k > 0 else 0.0

        # Raw statistics
        raw_sr = (record.runs_scored / record.balls_faced * 100) if record.balls_faced > 0 else prior_strike_rate
        raw_dr = (record.dismissals / record.balls_faced) if record.balls_faced > 0 else prior_dismissal_rate
        raw_dot = (record.dot_balls / record.balls_faced) if record.balls_faced > 0 else prior_dot_rate

        # Shrunken statistics
        shrunk_sr = shrinkage * raw_sr + (1 - shrinkage) * prior_strike_rate
        shrunk_dr = shrinkage * raw_dr + (1 - shrinkage) * prior_dismissal_rate
        shrunk_dot = shrinkage * raw_dot + (1 - shrinkage) * prior_dot_rate

        # Confidence label
        if n >= 50:
            confidence = 'HIGH'
        elif n >= 20:
            confidence = 'MEDIUM'
        elif n >= 5:
            confidence = 'LOW'
        else:
            confidence = 'PRIOR_ONLY'

        # Derived probabilities
        dismissal_prob_per_ball = shrunk_dr
        boundary_prob_per_ball = (record.fours + record.sixes) / max(record.balls_faced, 1) if record.balls_faced > 0 else 0.1
        six_prob_per_ball = record.sixes / max(record.balls_faced, 1) if record.balls_faced > 0 else 0.05

        # Expected balls if faced (based on historical average per match)
        expected_balls = record.balls_faced  # Simplified - would use innings model

        # Tactical advantage
        sr_advantage = shrunk_sr - 130.0
        dismissal_penalty = shrunk_dr * 100.0
        advantage_score = round(sr_advantage - dismissal_penalty, 2)

        if advantage_score > 10:
            tactical = 'Batter Dominant'
        elif advantage_score < -10:
            tactical = 'Bowler Dominant'
        else:
            tactical = 'Neutral'

        # Dismissal risk (0-1)
        dismissal_risk = min(1.0, shrunk_dr / 0.15)

        return ShrunkenMatchupStats(
            batter_id=record.batter_id,
            batter_name=record.batter_name,
            bowler_id=record.bowler_id,
            bowler_name=record.bowler_name,
            bowling_style=record.bowling_style,
            balls_faced=record.balls_faced,
            runs_scored=record.runs_scored,
            dismissals=record.dismissals,
            dot_balls=record.dot_balls,
            fours=record.fours,
            sixes=record.sixes,
            raw_strike_rate=raw_sr,
            raw_dismissal_rate=raw_dr,
            raw_dot_rate=raw_dot,
            shrunk_strike_rate=round(shrunk_sr, 2),
            shrunk_dismissal_rate=round(shrunk_dr, 4),
            shrunk_dot_rate=round(shrunk_dot, 4),
            sample_size=n,
            confidence_label=confidence,
            shrinkage_factor=round(shrinkage, 3),
            expected_balls_if_faced=round(expected_balls, 1),
            dismissal_probability_per_ball=round(dismissal_prob_per_ball, 4),
            boundary_probability_per_ball=round(boundary_prob_per_ball, 4),
            six_probability_per_ball=round(six_prob_per_ball, 4),
            tactical_advantage=tactical,
            batter_advantage_score=advantage_score,
            dismissal_risk=round(dismissal_risk, 3),
        )


class MatchupEngine:
    """
    Builds batter-bowler matchup intelligence for all 22 players.

    Calculates encounter probabilities and shrunken matchup statistics.
    """

    def __init__(self, shrinkage_engine: Optional[MatchupShrinkageEngine] = None):
        self.shrinkage = shrinkage_engine or MatchupShrinkageEngine()

    def build_matchups(
        self,
        players_a: List[Dict[str, Any]],
        players_b: List[Dict[str, Any]],
        historical_matchups: List[MatchupRecord],
        format: str = "T20",
    ) -> Dict[str, Any]:
        """
        Build complete matchup intelligence for cross-team pairs.

        Args:
            players_a: Team A players (batters)
            players_b: Team B players (bowlers)
            historical_matchups: Historical H2H records
            format: Match format

        Returns:
            Dict with batter_matchups, bowler_matchups, encounter_probabilities
        """
        # Index historical matchups by (batter, bowler)
        matchup_index = {}
        for m in historical_matchups:
            key = (m.batter_id, m.bowler_id)
            if key not in matchup_index:
                matchup_index[key] = []
            matchup_index[key].append(m)

        # Get prior statistics from all matchups
        all_srs = []
        all_drs = []
        for m in historical_matchups:
            if m.balls_faced > 0:
                all_srs.append(m.runs_scored / m.balls_faced * 100)
                all_drs.append(m.dismissals / m.balls_faced)

        prior_sr = sum(all_srs) / len(all_srs) if all_srs else 130.0
        prior_dr = sum(all_drs) / len(all_drs) if all_drs else 0.08

        # Build batter matchups
        batter_matchups = {}
        for batter in players_a:
            batter_id = batter['id']
            batter_name = batter['name']
            batter_matchups[batter_id] = {}

            for bowler in players_b:
                bowler_id = bowler['id']
                bowler_name = bowler['name']
                bowling_style = bowler.get('bowling_style', 'Unknown')

                key = (batter_id, bowler_id)
                if key in matchup_index:
                    # Aggregate multiple matchup records
                    records = matchup_index[key]
                    total_balls = sum(m.balls_faced for m in records)
                    total_runs = sum(m.runs_scored for m in records)
                    total_dismissals = sum(m.dismissals for m in records)
                    total_dots = sum(m.dot_balls for m in records)
                    total_fours = sum(m.fours for m in records)
                    total_sixes = sum(m.sixes for m in records)

                    agg_record = MatchupRecord(
                        batter_id=batter_id,
                        batter_name=batter_name,
                        bowler_id=bowler_id,
                        bowler_name=bowler_name,
                        balls_faced=total_balls,
                        runs_scored=total_runs,
                        dismissals=total_dismissals,
                        dots=total_dots,
                        fours=total_fours,
                        sixes=total_sixes,
                        bowling_style=bowling_style,
                        match_format=format,
                    )
                    shrunk = self.shrinkage.shrink_matchup(
                        agg_record, prior_sr, prior_dr, 0.45
                    )
                else:
                    # No historical data - use priors only
                    shrunk = ShrunkenMatchupStats(
                        batter_id=batter_id,
                        batter_name=batter_name,
                        bowler_id=bowler_id,
                        bowler_name=bowler_name,
                        bowling_style=bowling_style,
                        balls_faced=0,
                        runs_scored=0,
                        dismissals=0,
                        dot_balls=0,
                        fours=0,
                        sixes=0,
                        raw_strike_rate=prior_sr,
                        raw_dismissal_rate=prior_dr,
                        raw_dot_rate=0.45,
                        shrunk_strike_rate=prior_sr,
                        shrunk_dismissal_rate=prior_dr,
                        shrunk_dot_rate=0.45,
                        sample_size=0,
                        confidence_label='PRIOR_ONLY',
                        shrinkage_factor=0.0,
                        expected_balls_if_faced=0.0,
                        dismissal_probability_per_ball=prior_dr,
                        boundary_probability_per_ball=0.15,
                        six_probability_per_ball=0.05,
                        tactical_advantage='Neutral',
                        batter_advantage_score=0.0,
                        dismissal_risk=min(1.0, prior_dr / 0.15),
                    )

                batter_matchups[batter_id][bowler_id] = shrunk

        # Build bowler matchups (inverse)
        bowler_matchups = {}
        for bowler in players_b:
            bowler_id = bowler['id']
            bowler_matchups[bowler_id] = {}

            for batter in players_a:
                batter_id = batter['id']
                if batter_id in batter_matchups and bowler_id in batter_matchups[batter_id]:
                    bowler_matchups[bowler_id][batter_id] = batter_matchups[batter_id][bowler_id]

        # Calculate encounter probabilities
        encounter_probs = self._calculate_encounter_probabilities(
            players_a, players_b, batter_matchups
        )

        return {
            'batter_matchups': batter_matchups,
            'bowler_matchups': bowler_matchups,
            'encounter_probabilities': encounter_probs,
            'prior_strike_rate': prior_sr,
            'prior_dismissal_rate': prior_dr,
            'generated_at': __import__('datetime').datetime.now().isoformat(),
        }

    def _calculate_encounter_probabilities(
        self,
        players_a: List[Dict[str, Any]],
        players_b: List[Dict[str, Any]],
        batter_matchups: Dict[str, Dict[str, ShrunkenMatchupStats]],
    ) -> Dict[str, Dict[str, EncounterProbability]]:
        """
        Calculate probability that each batter-bowler pair will face each other.

        Based on batting position, bowling allocation, and match state.
        """
        encounters = {}

        for batter in players_a:
            batter_id = batter['id']
            bat_pos = batter.get('batting_order_projected', 5)
            prob_batting = batter.get('probability_of_batting', 0.9)
            expected_balls = batter.get('expected_balls_faced', 20)

            encounters[batter_id] = {}

            for bowler in players_b:
                bowler_id = bowler['id']
                expected_bowler_overs = bowler.get('expected_overs', 2.0)
                prob_bowling = bowler.get('probability_of_bowling', 0.5)

                # Encounter probability = P(batter bats) × P(bowler bowls) × P(they meet)
                # P(they meet) depends on overlap in overs and strike rotation
                overlap_prob = self._estimate_overlap_probability(
                    bat_pos, expected_balls, expected_bowler_overs
                )

                encounter_prob = prob_batting * prob_bowling * overlap_prob
                expected_deliveries = encounter_prob * expected_balls * 0.3  # Approx fraction vs this bowler

                encounters[batter_id][bowler_id] = EncounterProbability(
                    batter_id=batter_id,
                    bowler_id=bowler_id,
                    encounter_probability=round(encounter_prob, 3),
                    expected_deliveries=round(expected_deliveries, 1),
                    confidence=0.5 if batter_matchups.get(batter_id, {}).get(bowler_id, None) and batter_matchups[batter_id][bowler_id].sample_size > 0 else 0.2,
                    reasoning=f"Position {bat_pos} vs {bowler.get('bowling_style', 'unknown')} bowler",
                )

        return encounters

    def _estimate_overlap_probability(
        self,
        batting_position: float,
        expected_balls: float,
        expected_bowler_overs: float,
    ) -> float:
        """
        Estimate probability that a batter and bowler will face each other.

        Based on batting position (when they're in) and bowler overs (when they bowl).
        """
        # Simplified model: probability increases with more balls and more bowler overs
        # Batters in top 4 face more bowlers; lower order face fewer
        position_factor = max(0.1, 1.0 - (batting_position - 1) * 0.08)
        overs_factor = min(1.0, expected_bowler_overs / 4.0)  # Normalize to 4-over quota
        balls_factor = min(1.0, expected_balls / 40.0)  # Normalize to 40-ball innings

        return position_factor * overs_factor * balls_factor * 0.7  # Base encounter rate


@dataclass
class EncounterProbability:
    """Probability that batter and bowler will face each other."""
    batter_id: str
    bowler_id: str
    encounter_probability: float
    expected_deliveries: float
    confidence: float
    reasoning: str


# Module-level engine
_matchup_engine: Optional[MatchupEngine] = None


def get_matchup_engine() -> MatchupEngine:
    global _matchup_engine
    if _matchup_engine is None:
        _matchup_engine = MatchupEngine()
    return _matchup_engine
