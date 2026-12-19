"""
Player Intelligence Engine for DISHA 1.1 Grand League.

Processes raw match data (Excel/CSV) into fully-featured Player objects
with batting/bowling intelligence, expected opportunities, and uncertainty
quantification.

No data is fabricated - missing values are marked as unavailable.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import pandas as pd

from .models import Player, RoleType, BattingStyle


@dataclass
class PlayerIntelligence:
    """Complete intelligence profile for a single player."""
    player_id: str
    player_name: str
    team: str
    role: RoleType
    credits: float

    # Batting intelligence
    expected_batting_position: float
    batting_position_distribution: Dict[int, float]  # position -> probability
    expected_balls_faced: float
    balls_faced_distribution: Dict[int, float]
    probability_of_batting: float  # 0-1
    probability_of_meaningful_innings: float  # 0-1 (20+ balls or 20+ runs)

    # Bowling intelligence
    expected_overs: float
    overs_distribution: Dict[float, float]
    probability_of_bowling: float  # 0-1
    probability_of_completing_quota: float  # 0-1

    # Performance estimates
    expected_fantasy_points: float
    fantasy_points_ceiling: float  # P90
    fantasy_points_floor: float   # P10
    fantasy_points_std: float

    # Ownership
    projected_ownership: Optional[float]  # 0-100%, missing remains unknown
    captain_ownership: Optional[float]    # 0-100%
    vice_captain_ownership: Optional[float]  # 0-100%
    ownership_available: bool

    # Tactical role
    tactical_roles: List[str]  # e.g. ["powerplay_aggressor", "death_finisher"]
    role_probabilities: Dict[str, float]

    # Matchup intelligence
    batter_matchups: Dict[str, Dict[str, Any]]  # bowler_id -> matchup stats
    bowler_matchups: Dict[str, Dict[str, Any]]  # batter_id -> matchup stats

    # Context
    pitch_suitability: float  # 0-1
    weather_suitability: float  # 0-1
    form_score: float  # 0-100
    consistency_score: float  # 0-100

    # Data quality
    data_quality_score: float  # 0-1
    sample_size: int  # Number of historical matches
    last_updated: str = ""

    bowling_style: Optional[str] = None  # Bowling style if any

    @property
    def is_locked(self) -> bool:
        """Player is confirmed in playing XI."""
        return self.expected_batting_position > 0 or self.expected_overs > 0

    @property
    def is_differential(self) -> bool:
        """Player is low ownership with high ceiling."""
        return self.projected_ownership is not None and self.projected_ownership < 35.0 and self.fantasy_points_ceiling > self.expected_fantasy_points * 1.5


@dataclass
class MatchIntelligence:
    """Complete match intelligence for all 22 players."""
    match_id: str
    team_a: str
    team_b: str
    format: str
    venue: str
    toss_winner: Optional[str]
    toss_decision: Optional[str]
    xi_confirmed: bool

    players: Dict[str, PlayerIntelligence]  # player_id -> intelligence

    matchup_matrix: Dict[str, Dict[str, Any]]  # batter_id -> bowler_id -> matchup

    # Correlation data
    player_correlations: Dict[str, Dict[str, float]]  # player_id -> player_id -> correlation

    # Scenario probabilities
    scenario_probabilities: Dict[str, float]

    # Data provenance
    data_provenance: Dict[str, Any]
    generated_at: str

    def get_player(self, player_id: str) -> Optional[PlayerIntelligence]:
        return self.players.get(player_id)

    def get_team_players(self, team: str) -> List[PlayerIntelligence]:
        return [p for p in self.players.values() if p.team == team]

    def get_available_players(self) -> List[PlayerIntelligence]:
        """Players not yet dismissed/locked out."""
        return list(self.players.values())


class PlayerIntelligenceEngine:
    """Retired spreadsheet heuristic; use sourced player pool and matchday evidence."""
    def __init__(self, seed=None):
        self.seed = seed

    def load_excel_data(self, excel_path):
        return pd.read_excel(excel_path)

    def build_player_intelligence(self, *args, **kwargs):
        raise ValueError("Legacy Excel projections retired; use the evidence-bound matchday API with supplied pool, C/VC and joint scores")

    def create_player_objects(self, *args, **kwargs):
        raise ValueError("Legacy inferred Player conversion retired; submit sourced player pool directly")


# Module-level engine instance
_player_intel_engine: Optional[PlayerIntelligenceEngine] = None


def get_player_intel_engine(seed: Optional[int] = None) -> PlayerIntelligenceEngine:
    global _player_intel_engine
    if _player_intel_engine is None or seed is not None:
        _player_intel_engine = PlayerIntelligenceEngine(seed=seed)
    return _player_intel_engine
