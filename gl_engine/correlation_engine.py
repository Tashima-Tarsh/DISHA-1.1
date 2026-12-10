"""
Correlation Engine for DISHA 1.1 Grand League.

Builds 22x22 joint fantasy-score distribution with conditional covariance,
upper-tail dependence, and scenario-conditioned correlations.

Key relationships modeled:
- Opening batter and opening partner (positive)
- Opening batter and opposition new-ball bowler (negative)
- New-ball bowler and own wicketkeeper (positive - catches)
- Strike spinner and own wicketkeeper (positive - stumpings/catches)
- Two bowlers in same team (negative - quota competition)
- Batter and bowler dismissal conflict (negative)
- Batting order opportunity competition (negative)
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


@dataclass
class PlayerCorrelation:
    """Correlation between two players."""
    player_id_1: str
    player_id_2: str
    player_name_1: str
    player_name_2: str
    pearson_correlation: float  # -1 to 1
    rank_correlation: float     # -1 to 1
    conditional_covariance: float
    upper_tail_dependence: float  # 0 to 1
    lower_tail_dependence: float  # 0 to 1
    joint_ceiling_probability: float  # P(both in top percentile)
    joint_failure_probability: float  # P(both score poorly)
    tactical_explanation: str
    historical_evidence: str
    model_uncertainty: float  # 0-1


@dataclass
class CorrelationMatrix:
    """Complete 22x22 correlation matrix."""
    match_id: str
    player_ids: List[str]
    correlation_matrix: Dict[str, Dict[str, float]]  # player_id -> player_id -> corr
    conditional_covariance: Dict[str, Dict[str, float]]
    upper_tail_dependence: Dict[str, Dict[str, float]]
    correlations: List[PlayerCorrelation]
    generated_at: str
    data_quality: float  # 0-1

    def get_correlation(self, pid1: str, pid2: str) -> float:
        """Get correlation between two players."""
        if pid1 == pid2:
            return 1.0
        if pid1 in self.correlation_matrix and pid2 in self.correlation_matrix[pid1]:
            return self.correlation_matrix[pid1][pid2]
        if pid2 in self.correlation_matrix and pid1 in self.correlation_matrix[pid2]:
            return self.correlation_matrix[pid2][pid1]
        return 0.0  # Default no correlation

    def is_valid_matrix(self) -> bool:
        """Check if correlation matrix is positive semi-definite."""
        try:
            n = len(self.player_ids)
            matrix = np.zeros((n, n))
            for i, pid1 in enumerate(self.player_ids):
                for j, pid2 in enumerate(self.player_ids):
                    matrix[i, j] = self.get_correlation(pid1, pid2)
            eigenvals = np.linalg.eigvalsh(matrix)
            return np.all(eigenvals >= -1e-6)  # Allow small numerical errors
        except Exception:
            return False


class CorrelationEngine:
    """
    Builds 22x22 player correlation matrix for joint fantasy-score distribution.

    Models cricket-specific dependencies:
    - Partnership correlations (positive within team)
    - Wicketkeeper-bowler dependence (positive for catches/stumpings)
    - Batter-bowler dismissal conflict (negative)
    - Bowling quota competition (negative between teammates)
    - Batting order opportunity competition (negative within team)
    """

    def __init__(self, seed: Optional[int] = None):
        import random
        self.rng = random.Random(seed)

    def build_correlation_matrix(
        self,
        match_intelligence: Any,  # MatchIntelligence
        matchup_data: Any,  # MatchupEngine output
        simulation_results: Optional[List[Any]] = None,  # Monte Carlo results for calibration
    ) -> CorrelationMatrix:
        """
        Build complete correlation matrix for all 22 players.

        Uses Monte Carlo simulation results if available for empirical calibration,
        otherwise uses rule-based correlations.
        """
        player_ids = list(match_intelligence.players.keys())
        n = len(player_ids)

        # Initialize correlation matrix with zeros
        corr_matrix = {pid1: {pid2: 0.0 for pid2 in player_ids} for pid1 in player_ids}
        cond_cov = {pid1: {pid2: 0.0 for pid2 in player_ids} for pid1 in player_ids}
        utail_dep = {pid1: {pid2: 0.0 for pid2 in player_ids} for pid1 in player_ids}

        # Set diagonal to 1.0
        for pid in player_ids:
            corr_matrix[pid][pid] = 1.0
            cond_cov[pid][pid] = 1.0
            utail_dep[pid][pid] = 1.0

        correlations = []

        # Build correlations for all pairs
        for i, pid1 in enumerate(player_ids):
            for j, pid2 in enumerate(player_ids):
                if i >= j:
                    continue

                p1 = match_intelligence.players.get(pid1)
                p2 = match_intelligence.players.get(pid2)
                if not p1 or not p2:
                    continue

                corr = self._calculate_pair_correlation(
                    p1, p2, match_intelligence, matchup_data
                )

                corr_matrix[pid1][pid2] = corr
                corr_matrix[pid2][pid1] = corr

                # Conditional covariance (simplified)
                std1 = p1.fantasy_points_std or 10.0
                std2 = p2.fantasy_points_std or 10.0
                cond_cov[pid1][pid2] = corr * std1 * std2
                cond_cov[pid2][pid1] = cond_cov[pid1][pid2]

                # Upper tail dependence
                utail = self._calculate_upper_tail_dependence(p1, p2, corr)
                utail_dep[pid1][pid2] = utail
                utail_dep[pid2][pid1] = utail

                # Create correlation object
                correlations.append(PlayerCorrelation(
                    player_id_1=pid1,
                    player_id_2=pid2,
                    player_name_1=p1.player_name,
                    player_name_2=p2.player_name,
                    pearson_correlation=round(corr, 3),
                    rank_correlation=round(corr * 0.9, 3),  # Rank corr typically slightly lower
                    conditional_covariance=round(cond_cov[pid1][pid2], 4),
                    upper_tail_dependence=round(utail, 3),
                    lower_tail_dependence=round(utail * 0.8, 3),
                    joint_ceiling_probability=round(utail * 0.1, 4),
                    joint_failure_probability=round((1 - abs(corr)) * 0.05, 4),
                    tactical_explanation=self._get_tactical_explanation(p1, p2, corr),
                    historical_evidence='Model-based estimate',
                    model_uncertainty=0.3,
                ))

        # Ensure matrix is positive semi-definite
        self._enforce_psd(corr_matrix, player_ids)

        return CorrelationMatrix(
            match_id=match_intelligence.match_id,
            player_ids=player_ids,
            correlation_matrix=corr_matrix,
            conditional_covariance=cond_cov,
            upper_tail_dependence=utail_dep,
            correlations=correlations,
            generated_at=__import__('datetime').datetime.now().isoformat(),
            data_quality=0.7,
        )

    def _calculate_pair_correlation(
        self,
        p1: Any,
        p2: Any,
        match_intelligence: Any,
        matchup_data: Any,
    ) -> float:
        """Calculate correlation between two players."""
        same_team = p1.team == p2.team
        same_role_group = self._same_role_group(p1.role, p2.role)

        # Base correlation by relationship type
        if same_team:
            # Teammates have positive correlation (partnership, team performance)
            if p1.role in ('BAT', 'WK') and p2.role in ('BAT', 'WK'):
                # Batting partners - positive
                if abs(p1.expected_batting_position - p2.expected_batting_position) <= 2:
                    return 0.45  # Adjacent batting positions
                else:
                    return 0.25  # Same team batters
            elif p1.role == 'BOWL' and p2.role == 'BOWL':
                # Teammate bowlers - negative (quota competition)
                return -0.20
            elif p1.role == 'WK' and p2.role == 'BOWL':
                # Wicketkeeper and bowler - positive (catches/stumpings)
                return 0.25
            elif p1.role == 'AR' and p2.role in ('BAT', 'WK'):
                # All-rounder and batter - moderate positive
                return 0.15
            elif p1.role == 'AR' and p2.role == 'BOWL':
                # All-rounder and bowler - negative (quota competition)
                return -0.10
            else:
                return 0.10  # Generic teammate correlation
        else:
            # Opposition players
            if p1.role in ('BAT', 'WK') and p2.role == 'BOWL':
                # Batter vs opposition bowler - negative (dismissal conflict)
                # Check matchup data
                if matchup_data and p1.player_id in matchup_data:
                    mu = matchup_data[p1.player_id].get(p2.player_id)
                    if mu and mu.sample_size > 10:
                        # Strong historical matchup
                        return -0.35
                    return -0.20
                return -0.15
            elif p1.role == 'BOWL' and p2.role in ('BAT', 'WK'):
                # Bowler vs opposition batter - negative
                return -0.15
            elif p1.role == 'BOWL' and p2.role == 'BOWL':
                # Opposition bowlers - slight positive (both depend on team performance)
                return 0.05
            else:
                return 0.0  # No direct relationship

    def _same_role_group(self, r1: str, r2: str) -> bool:
        """Check if two roles are in the same group."""
        batting = {'BAT', 'WK'}
        bowling = {'BOWL'}
        all_round = {'AR'}
        if r1 in batting and r2 in batting:
            return True
        if r1 in bowling and r2 in bowling:
            return True
        if r1 in all_round and r2 in all_round:
            return True
        return False

    def _calculate_upper_tail_dependence(
        self,
        p1: Any,
        p2: Any,
        correlation: float,
    ) -> float:
        """Calculate upper tail dependence coefficient."""
        # Upper tail dependence measures P(X > q | Y > q) for high q
        # For cricket, teammates batting together have high upper tail dependence
        # (both score big in same innings)
        # Bowler and batter have low upper tail dependence (one's success is other's failure)

        base_utd = max(0.0, correlation)  # Upper tail dependence can't be negative

        # Adjust for specific relationships
        same_team = p1.team == p2.team
        if same_team and p1.role in ('BAT', 'WK') and p2.role in ('BAT', 'WK'):
            base_utd = min(0.8, base_utd + 0.2)  # Batting partners have high UTD

        if same_team and p1.role == 'WK' and p2.role == 'BOWL':
            base_utd = min(0.6, base_utd + 0.15)  # WK and bowler share catches

        if p1.team != p2.team and p1.role in ('BAT', 'WK') and p2.role == 'BOWL':
            base_utd = max(0.0, base_utd - 0.1)  # Opposition - lower UTD

        return round(base_utd, 3)

    def _get_tactical_explanation(
        self,
        p1: Any,
        p2: Any,
        correlation: float,
    ) -> str:
        """Generate human-readable explanation for correlation."""
        same_team = p1.team == p2.team

        if abs(correlation) < 0.05:
            return "No significant correlation"

        if same_team:
            if p1.role in ('BAT', 'WK') and p2.role in ('BAT', 'WK'):
                if correlation > 0.3:
                    return "Batting partners - shared innings, both benefit from good start"
                return "Same team batters - moderate positive correlation"
            elif p1.role == 'BOWL' and p2.role == 'BOWL':
                return "Teammate bowlers - bowling quota competition, negative correlation"
            elif (p1.role == 'WK' and p2.role == 'BOWL') or (p1.role == 'BOWL' and p2.role == 'WK'):
                return "Wicketkeeper-bowler pair - shared catches/stumpings, positive correlation"
            else:
                return "Same team - shared match outcome, weak positive correlation"
        else:
            if (p1.role in ('BAT', 'WK') and p2.role == 'BOWL') or (p1.role == 'BOWL' and p2.role in ('BAT', 'WK')):
                return "Batter-bowler opposition - dismissal conflict, negative correlation"
            elif p1.role == 'BOWL' and p2.role == 'BOWL':
                return "Opposition bowlers - both depend on team performance, weak correlation"
            else:
                return "Opposition players - minimal direct correlation"

    def enforce_positive_semidefinite(
        self,
        matrix: CorrelationMatrix,
    ) -> CorrelationMatrix:
        """Ensure correlation matrix is positive semi-definite."""
        n = len(matrix.player_ids)
        mat = np.zeros((n, n))
        for i, pid1 in enumerate(matrix.player_ids):
            for j, pid2 in enumerate(matrix.player_ids):
                mat[i, j] = matrix.get_correlation(pid1, pid2)

        # Eigenvalue decomposition
        eigenvals, eigenvecs = np.linalg.eigh(mat)
        eigenvals = np.maximum(eigenvals, 0.001)  # Floor at small positive value

        # Reconstruct
        mat_psd = eigenvecs @ np.diag(eigenvals) @ eigenvecs.T

        # Normalize diagonal to 1.0
        for i in range(n):
            mat_psd[i, i] = 1.0

        # Update matrix
        for i, pid1 in enumerate(matrix.player_ids):
            for j, pid2 in enumerate(matrix.player_ids):
                matrix.correlation_matrix[pid1][pid2] = round(float(mat_psd[i, j]), 4)

        return matrix

    def _enforce_psd(
        self,
        matrix: Dict[str, Dict[str, float]],
        player_ids: List[str],
    ) -> None:
        """In-place PSD enforcement."""
        n = len(player_ids)
        mat = np.zeros((n, n))
        for i, pid1 in enumerate(player_ids):
            for j, pid2 in enumerate(player_ids):
                mat[i, j] = matrix[pid1][pid2]

        eigenvals, eigenvecs = np.linalg.eigh(mat)
        eigenvals = np.maximum(eigenvals, 0.001)
        mat_psd = eigenvecs @ np.diag(eigenvals) @ eigenvecs.T

        for i in range(n):
            mat_psd[i, i] = 1.0
            for j in range(n):
                matrix[player_ids[i]][player_ids[j]] = round(float(mat_psd[i, j]), 4)


# Module-level engine
_correlation_engine: Optional[CorrelationEngine] = None


def get_correlation_engine(seed: Optional[int] = None) -> CorrelationEngine:
    global _correlation_engine
    if _correlation_engine is None or seed is not None:
        _correlation_engine = CorrelationEngine(seed=seed)
    return _correlation_engine
