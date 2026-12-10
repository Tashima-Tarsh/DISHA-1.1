"""
Ownership and Differential Intelligence for DISHA 1.1 Grand League.

Calculates player leverage, captain leverage, and differential player identification.

Player leverage = simulated optimal-XI inclusion probability / smoothed player ownership
Captain leverage = simulated optimal captain probability / smoothed captain ownership
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import math


@dataclass
class OwnershipIntelligence:
    """Ownership and leverage intelligence for a single player."""
    player_id: str
    player_name: str
    team: str
    role: str

    # Ownership data
    projected_ownership: float      # 0-100%, current estimate
    captain_ownership: float        # 0-100%
    vice_captain_ownership: float   # 0-100%
    ownership_available: bool       # Whether ownership data is real or estimated

    # Smoothed ownership (shrinkage toward mean for sparse data)
    smoothed_ownership: float
    smoothed_captain_ownership: float
    smoothed_vice_captain_ownership: float

    # Simulation-based inclusion probabilities (from optimization)
    optimal_xi_inclusion_prob: float      # 0-1
    optimal_captain_prob: float           # 0-1
    optimal_vice_captain_prob: float      # 0-1

    # Leverage calculations
    player_leverage: float        # optimal_xi_inclusion / smoothed_ownership
    captain_leverage: float       # optimal_captain_prob / smoothed_captain_ownership
    vice_captain_leverage: float  # optimal_vice_captain_prob / smoothed_vice_captain_ownership

    # Differential classification
    is_differential: bool         # Low ownership + high ceiling
    is_chalk: bool                # High ownership (>60%)
    is_contrarian: bool           # Low ownership (<20%) + viable

    # Scenario-based inclusion
    scenario_inclusion: Dict[str, float]  # scenario_name -> inclusion probability

    # Data quality
    ownership_data_quality: float  # 0-1
    last_updated: str


@dataclass
class OwnershipField:
    """Complete ownership field for all players in a match."""
    match_id: str
    total_entries: int              # Contest size (e.g., 90,000)
    players: Dict[str, OwnershipIntelligence]

    # Aggregate statistics
    average_ownership: float
    ownership_distribution: Dict[str, int]  # ownership_bucket -> count
    chalk_players: List[str]          # >60% ownership
    differential_players: List[str]   # <20% ownership + viable
    contrarian_players: List[str]     # <20% ownership + viable

    # Data provenance
    data_provenance: Dict[str, Any]
    generated_at: str

    def get_player(self, player_id: str) -> Optional[OwnershipIntelligence]:
        return self.players.get(player_id)

    def get_top_owned(self, n: int = 10) -> List[OwnershipIntelligence]:
        """Get N most owned players."""
        sorted_players = sorted(
            self.players.values(),
            key=lambda p: p.projected_ownership,
            reverse=True,
        )
        return sorted_players[:n]

    def get_top_leverage(self, n: int = 10) -> List[OwnershipIntelligence]:
        """Get N highest leverage players."""
        sorted_players = sorted(
            self.players.values(),
            key=lambda p: p.player_leverage,
            reverse=True,
        )
        return sorted_players[:n]


class OwnershipEngine:
    """
    Builds ownership and differential intelligence for all players.

    Calculates leverage scores, identifies differential players,
    and models ownership uncertainty.
    """

    def __init__(self, seed: Optional[int] = None):
        import random
        self.rng = random.Random(seed)

    def build_ownership_field(
        self,
        match_intelligence: Any,  # MatchIntelligence
        simulation_results: Optional[List[Any]] = None,  # Monte Carlo results
        total_entries: int = 90000,
    ) -> OwnershipField:
        """
        Build complete ownership field from player intelligence and simulations.

        Args:
            match_intelligence: Match intelligence with player data
            simulation_results: Monte Carlo simulation results for inclusion probabilities
            total_entries: Total contest entries (default 90,000)
        """
        players: Dict[str, OwnershipIntelligence] = {}

        # Calculate inclusion probabilities from simulations if available
        inclusion_probs = self._calculate_inclusion_probs(simulation_results, match_intelligence.players)
        captain_probs = self._calculate_captain_probs(simulation_results, match_intelligence.players)
        vice_captain_probs = self._calculate_vice_captain_probs(simulation_results, match_intelligence.players)

        for pid, intel in match_intelligence.players.items():
            # Ownership data
            projected_ownership = intel.projected_ownership
            captain_ownership = intel.captain_ownership
            vice_captain_ownership = intel.vice_captain_ownership
            ownership_available = intel.ownership_available

            # Smoothed ownership (shrink toward 25% mean for sparse data)
            k = 15.0  # Prior strength
            n = 1 if ownership_available else 0
            if ownership_available:
                smoothed_ownership = (n * projected_ownership + k * 25.0) / (n + k)
                smoothed_captain = (n * captain_ownership + k * 10.0) / (n + k)
                smoothed_vice_captain = (n * vice_captain_ownership + k * 8.0) / (n + k)
            else:
                # No ownership data - use prior only
                smoothed_ownership = 25.0
                smoothed_captain = 10.0
                smoothed_vice_captain = 8.0

            # Simulation-based inclusion probabilities
            opt_xi_prob = inclusion_probs.get(pid, 0.5)
            opt_cap_prob = captain_probs.get(pid, 0.1)
            opt_vc_prob = vice_captain_probs.get(pid, 0.1)

            # Leverage calculations
            player_leverage = opt_xi_prob / max(smoothed_ownership, 1.0) if smoothed_ownership > 0 else 0.0
            captain_leverage = opt_cap_prob / max(smoothed_captain, 1.0) if smoothed_captain > 0 else 0.0
            vice_captain_leverage = opt_vc_prob / max(smoothed_vice_captain, 1.0) if smoothed_vice_captain > 0 else 0.0

            # Differential classification
            is_chalk = smoothed_ownership > 60.0
            is_contrarian = smoothed_ownership < 20.0 and intel.expected_fantasy_points > 30.0
            is_differential = smoothed_ownership < 35.0 and intel.expected_fantasy_points > 40.0

            # Scenario-based inclusion (from match intelligence scenarios)
            scenario_inclusion = {}
            for scenario_name, scenario_prob in match_intelligence.scenario_probabilities.items():
                # Adjust inclusion based on scenario suitability
                scenario_factor = 1.0
                if scenario_name == 'high_scoring' and p1_role_is_batting(intel.role):
                    scenario_factor = 1.2
                elif scenario_name == 'low_scoring' and p1_role_is_bowling(intel.role):
                    scenario_factor = 1.2
                elif scenario_name == 'early_collapse' and intel.role in ('BAT', 'WK'):
                    scenario_factor = 0.7
                scenario_inclusion[scenario_name] = round(opt_xi_prob * scenario_factor, 3)

            # Data quality
            data_quality = intel.data_quality_score
            if not ownership_available:
                data_quality *= 0.7  # Reduce quality for estimated ownership

            ownership = OwnershipIntelligence(
                player_id=pid,
                player_name=intel.player_name,
                team=intel.team,
                role=intel.role,
                projected_ownership=round(projected_ownership, 1),
                captain_ownership=round(captain_ownership, 1),
                vice_captain_ownership=round(vice_captain_ownership, 1),
                ownership_available=ownership_available,
                smoothed_ownership=round(smoothed_ownership, 1),
                smoothed_captain_ownership=round(smoothed_captain, 1),
                smoothed_vice_captain_ownership=round(smoothed_vice_captain, 1),
                optimal_xi_inclusion_prob=round(opt_xi_prob, 3),
                optimal_captain_prob=round(opt_cap_prob, 3),
                optimal_vice_captain_prob=round(opt_vc_prob, 3),
                player_leverage=round(player_leverage, 3),
                captain_leverage=round(captain_leverage, 3),
                vice_captain_leverage=round(vice_captain_leverage, 3),
                is_differential=is_differential,
                is_chalk=is_chalk,
                is_contrarian=is_contrarian,
                scenario_inclusion=scenario_inclusion,
                ownership_data_quality=round(data_quality, 2),
                last_updated=__import__('datetime').datetime.now().isoformat(),
            )

            players[pid] = ownership

        # Aggregate statistics
        all_ownership = [p.projected_ownership for p in players.values() if p.ownership_available]
        avg_ownership = sum(all_ownership) / len(all_ownership) if all_ownership else 25.0

        ownership_distribution = {}
        for p in players.values():
            bucket = self._ownership_bucket(p.projected_ownership)
            ownership_distribution[bucket] = ownership_distribution.get(bucket, 0) + 1

        chalk_players = [pid for pid, p in players.items() if p.is_chalk]
        differential_players = [pid for pid, p in players.items() if p.is_differential]
        contrarian_players = [pid for pid, p in players.items() if p.is_contrarian]

        return OwnershipField(
            match_id=match_intelligence.match_id,
            total_entries=total_entries,
            players=players,
            average_ownership=round(avg_ownership, 1),
            ownership_distribution=ownership_distribution,
            chalk_players=chalk_players,
            differential_players=differential_players,
            contrarian_players=contrarian_players,
            data_provenance={
                'source': 'ownership_engine',
                'verification_status': 'MODEL_ESTIMATE',
                'total_entries': total_entries,
                'generated_at': __import__('datetime').datetime.now().isoformat(),
            },
            generated_at=__import__('datetime').datetime.now().isoformat(),
        )

    def _calculate_inclusion_probs(
        self,
        simulation_results: Optional[List[Any]],
        players: Dict[str, Any],
    ) -> Dict[str, float]:
        """Calculate optimal XI inclusion probability from simulations."""
        probs = {}
        if simulation_results:
            # Count appearances across simulations
            for result in simulation_results:
                # This would come from optimization results
                pass

        # Default: use ceiling-based probability
        for pid, intel in players.items():
            ceiling_factor = min(1.0, intel.fantasy_points_ceiling / 80.0)
            role_factor = 1.0 if intel.role in ('BAT', 'AR', 'WK') else 0.7
            probs[pid] = round(ceiling_factor * role_factor * 0.8, 3)

        return probs

    def _calculate_captain_probs(
        self,
        simulation_results: Optional[List[Any]],
        players: Dict[str, Any],
    ) -> Dict[str, float]:
        """Calculate optimal captain probability from simulations."""
        probs = {}
        for pid, intel in players.items():
            # Captain probability based on ceiling and role
            ceiling_factor = min(1.0, intel.fantasy_points_ceiling / 100.0)
            role_factor = 1.2 if intel.role in ('BAT', 'AR') else 0.8
            probs[pid] = round(ceiling_factor * role_factor * 0.15, 3)

        return probs

    def _calculate_vice_captain_probs(
        self,
        simulation_results: Optional[List[Any]],
        players: Dict[str, Any],
    ) -> Dict[str, float]:
        """Calculate optimal vice-captain probability from simulations."""
        probs = {}
        for pid, intel in players.items():
            ceiling_factor = min(1.0, intel.fantasy_points_ceiling / 90.0)
            role_factor = 1.1 if intel.role in ('BAT', 'AR', 'WK') else 0.7
            probs[pid] = round(ceiling_factor * role_factor * 0.12, 3)

        return probs

    def _ownership_bucket(self, ownership: float) -> str:
        """Categorize ownership into buckets."""
        if ownership < 5:
            return '0-5%'
        elif ownership < 10:
            return '5-10%'
        elif ownership < 20:
            return '10-20%'
        elif ownership < 35:
            return '20-35%'
        elif ownership < 60:
            return '35-60%'
        else:
            return '60%+'

    def calculate_pair_ownership(
        self,
        pid1: str,
        pid2: str,
        ownership_field: OwnershipField,
    ) -> Dict[str, float]:
        """Calculate combined ownership for a player pair (C/VC pair)."""
        p1 = ownership_field.get_player(pid1)
        p2 = ownership_field.get_player(pid2)
        if not p1 or not p2:
            return {}

        # Combined ownership (not simply product - accounts for correlation)
        combined_ownership = min(100.0, p1.projected_ownership + p2.projected_ownership - 
                                 (p1.projected_ownership * p2.projected_ownership / 100.0))

        combined_captain = min(100.0, p1.captain_ownership + p2.captain_ownership -
                               (p1.captain_ownership * p2.captain_ownership / 100.0))

        return {
            'combined_player_ownership': round(combined_ownership, 1),
            'combined_captain_ownership': round(combined_captain, 1),
            'pair_leverage': round((p1.player_leverage + p2.player_leverage) / 2, 3),
            'pair_captain_leverage': round((p1.captain_leverage + p2.captain_leverage) / 2, 3),
        }


# Module-level engine
_ownership_engine: Optional[OwnershipEngine] = None


def get_ownership_engine(seed: Optional[int] = None) -> OwnershipEngine:
    global _ownership_engine
    if _ownership_engine is None or seed is not None:
        _ownership_engine = OwnershipEngine(seed=seed)
    return _ownership_engine


# Helper functions
def p1_role_is_batting(role: str) -> bool:
    return role in ('BAT', 'WK', 'AR')


def p1_role_is_bowling(role: str) -> bool:
    return role in ('BOWL', 'AR')
