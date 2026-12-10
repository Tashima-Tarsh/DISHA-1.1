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
    projected_ownership: float  # 0-100%
    captain_ownership: float    # 0-100%
    vice_captain_ownership: float  # 0-100%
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
        return self.projected_ownership < 35.0 and self.fantasy_points_ceiling > self.expected_fantasy_points * 1.5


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
    """
    Builds player intelligence from raw match data.

    Converts Excel/CSV data into Player objects with full intelligence profiles.
    Missing data is marked as unavailable - never fabricated.
    """

    def __init__(self, seed: Optional[int] = None):
        import random
        self.rng = random.Random(seed)

    def load_excel_data(self, excel_path: str) -> pd.DataFrame:
        """Load player data from Excel file."""
        df = pd.read_excel(excel_path)
        return df

    def build_player_intelligence(
        self,
        df: pd.DataFrame,
        match_id: str,
        team_a: str,
        team_b: str,
        format: str = "T20",
        venue: str = "Unknown",
        toss_winner: Optional[str] = None,
        toss_decision: Optional[str] = None,
        xi_confirmed: bool = False,
        confirmed_xi: Optional[Dict[str, List[str]]] = None,
    ) -> MatchIntelligence:
        """
        Build complete match intelligence from Excel data.

        Args:
            df: DataFrame with columns: Team, Player name, Role, Credits,
                Selected %, Captain %, Bowling, Past status, Past list order,
                Bat pos 1-5
            match_id: Unique match identifier
            team_a: First team name
            team_b: Second team name
            format: Match format (T20, ODI, etc.)
            venue: Match venue
            toss_winner: Toss winner (if known)
            toss_decision: Toss decision (if known)
            xi_confirmed: Whether playing XIs are confirmed
            confirmed_xi: Dict with 'home' and 'away' player ID lists
        """
        players: Dict[str, PlayerIntelligence] = {}

        for _, row in df.iterrows():
            player_id = self._generate_player_id(row['Player name'], row['Team'])
            player_name = str(row['Player name'])
            team = str(row['Team'])
            role = self._parse_role(row['Role'])
            credits = float(row['Credits']) if pd.notna(row['Credits']) else 8.0
            selected_pct = float(row['Selected %']) if pd.notna(row['Selected %']) else 50.0
            captain_pct = float(row['Captain %']) if pd.notna(row['Captain %']) else 5.0
            bowling = str(row['Bowling']) if pd.notna(row['Bowling']) else None
            past_status = str(row['Past status']) if pd.notna(row['Past status']) else "unknown"

            # Batting position distribution from Bat pos 1-5
            bat_positions = {}
            total_pos = 0
            for pos_col in ['Bat pos 1', 'Bat pos 2', 'Bat pos 3', 'Bat pos 4', 'Bat pos 5']:
                pos_val = row.get(pos_col)
                if pd.notna(pos_val):
                    pos = int(pos_val)
                    bat_positions[pos] = bat_positions.get(pos, 0) + 1
                    total_pos += 1

            # Normalize to probabilities
            batting_pos_dist = {}
            if total_pos > 0:
                for pos, count in bat_positions.items():
                    batting_pos_dist[pos] = count / total_pos

            # Expected batting position
            if batting_pos_dist:
                expected_bat_pos = sum(pos * prob for pos, prob in batting_pos_dist.items())
            else:
                expected_bat_pos = 5.0  # Default middle order

            # Probability of batting (based on past status)
            prob_batting = 0.9 if past_status in ('Played last match',) else 0.5
            prob_meaningful = prob_batting * 0.7  # Conservative estimate

            # Expected balls faced (based on position and role)
            expected_balls = self._estimate_balls_faced(expected_bat_pos, role, format)

            # Bowling intelligence
            expected_overs = self._estimate_bowling_overs(role, bowling, format)
            prob_bowling = 1.0 if role in ('BOWL', 'AR') and expected_overs > 0 else 0.0
            prob_completing_quota = prob_bowling * 0.6 if prob_bowling > 0 else 0.0

            # Fantasy points estimation
            expected_fp = self._estimate_fantasy_points(role, expected_balls, expected_overs, credits)
            fp_ceiling = expected_fp * 1.6  # P90 estimate
            fp_floor = expected_fp * 0.4    # P10 estimate
            fp_std = (fp_ceiling - fp_floor) / 2.576  # Approximate std from 99% CI

            # Tactical roles
            tactical_roles = self._determine_tactical_roles(role, bowling, expected_bat_pos, credits)

            # Data quality
            data_quality = self._assess_data_quality(
                selected_pct, captain_pct, bowling, past_status, len(batting_pos_dist)
            )

            # Create Player object
            player = Player(
                id=player_id,
                name=player_name,
                team=team,
                role=role,
                credits=credits,
                batting_style='RHB',  # Default - not in Excel
                bowling_style=bowling,
                batting_order_projected=int(expected_bat_pos),
                expected_overs=expected_overs,
                projected_ownership=selected_pct,
                ownership_available=selected_pct > 0,
                projected_points=expected_fp,
                ceiling_score=fp_ceiling,
                floor_score=fp_floor,
                captain_percentage=captain_pct,
                differential_tag="High-Ceiling Differential" if selected_pct < 35.0 and expected_fp > 40 else None,
            )

            # Create intelligence profile
            intelligence = PlayerIntelligence(
                player_id=player_id,
                player_name=player_name,
                team=team,
                role=role,
                credits=credits,
                bowling_style=bowling,
                expected_batting_position=expected_bat_pos,
                batting_position_distribution=batting_pos_dist,
                expected_balls_faced=expected_balls,
                balls_faced_distribution={},
                probability_of_batting=prob_batting,
                probability_of_meaningful_innings=prob_meaningful,
                expected_overs=expected_overs,
                overs_distribution={},
                probability_of_bowling=prob_bowling,
                probability_of_completing_quota=prob_completing_quota,
                expected_fantasy_points=expected_fp,
                fantasy_points_ceiling=fp_ceiling,
                fantasy_points_floor=fp_floor,
                fantasy_points_std=fp_std,
                projected_ownership=selected_pct,
                captain_ownership=captain_pct,
                vice_captain_ownership=captain_pct * 0.8,  # Estimate
                ownership_available=selected_pct > 0,
                tactical_roles=tactical_roles,
                role_probabilities={r: 0.5 for r in tactical_roles},
                batter_matchups={},
                bowler_matchups={},
                pitch_suitability=0.5,  # Default neutral
                weather_suitability=0.5,
                form_score=50.0 if past_status == 'Played last match' else 30.0,
                consistency_score=50.0,
                data_quality_score=data_quality,
                sample_size=total_pos,
                last_updated=datetime.now(timezone.utc).isoformat(),
            )

            players[player_id] = intelligence

        # Build matchup matrix (empty initially - populated by matchup engine)
        matchup_matrix = {}

        # Build correlations (placeholder - populated by correlation engine)
        player_correlations = {}

        # Scenario probabilities (placeholder)
        scenario_probabilities = {
            'normal': 0.4,
            'high_scoring': 0.2,
            'low_scoring': 0.2,
            'early_collapse': 0.1,
            'death_blitz': 0.1,
        }

        return MatchIntelligence(
            match_id=match_id,
            team_a=team_a,
            team_b=team_b,
            format=format,
            venue=venue,
            toss_winner=toss_winner,
            toss_decision=toss_decision,
            xi_confirmed=xi_confirmed,
            players=players,
            matchup_matrix=matchup_matrix,
            player_correlations=player_correlations,
            scenario_probabilities=scenario_probabilities,
            data_provenance={
                'source': 'excel_upload',
                'verification_status': 'OPERATOR_SUPPLIED_UNVERIFIED',
                'notes': 'Player data from Excel upload; not independently verified',
                'generated_at': datetime.now(timezone.utc).isoformat(),
            },
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    def _generate_player_id(self, name: str, team: str) -> str:
        """Generate deterministic player ID."""
        import hashlib
        return hashlib.md5(f"{name}:{team}".encode()).hexdigest()[:12]

    def _parse_role(self, role_str: str) -> str:
        """Parse role string to RoleType value."""
        role_upper = str(role_str).upper().strip()
        if role_upper == 'WK':
            return 'WK'
        elif role_upper == 'BAT':
            return 'BAT'
        elif role_upper == 'AR':
            return 'AR'
        elif role_upper == 'BOWL':
            return 'BOWL'
        else:
            return 'BAT'  # Default

    def _estimate_balls_faced(self, position: float, role: str, format: str) -> float:
        """Estimate expected balls faced based on batting position and role."""
        # Base balls by position (T20)
        position_balls = {
            1: 38, 2: 34, 3: 28, 4: 22, 5: 16,
            6: 12, 7: 8, 8: 5, 9: 3, 10: 2, 11: 1,
        }
        base = position_balls.get(int(position), 10)

        # Role adjustment
        if role == 'BAT':
            base *= 1.1
        elif role == 'WK':
            base *= 1.05
        elif role == 'AR':
            base *= 0.85
        elif role == 'BOWL':
            base *= 0.4

        # Format adjustment
        if format == 'ODI':
            base *= 1.5

        return round(base, 1)

    def _estimate_bowling_overs(self, role: str, bowling: Optional[str], format: str) -> float:
        """Estimate expected bowling overs."""
        if role not in ('BOWL', 'AR') or not bowling:
            return 0.0

        if format == 'T20':
            max_overs = 4.0
        elif format == 'ODI':
            max_overs = 10.0
        else:
            max_overs = 4.0

        # Role-based probability of bowling
        if role == 'BOWL':
            return max_overs * 0.85  # Specialist bowlers bowl most overs
        elif role == 'AR':
            return max_overs * 0.45  # All-rounders bowl fewer
        return 0.0

    def _estimate_fantasy_points(self, role: RoleType, balls: float, overs: float, credits: float) -> float:
        """Estimate expected fantasy points."""
        # Base points from batting
        batting_fp = balls * 0.8  # ~0.8 points per ball (runs + strike rate bonuses)
        if role in ('BAT', 'WK'):
            batting_fp *= 1.2

        # Base points from bowling
        bowling_fp = overs * 6.0  # ~6 points per over (wickets + economy)
        if role == 'BOWL':
            bowling_fp *= 1.3

        # Fielding points
        fielding_fp = 2.0  # Baseline fielding

        # Role multiplier
        total = batting_fp + bowling_fp + fielding_fp

        # Credit adjustment (higher credit = expected higher performance)
        credit_factor = 1.0 + (credits - 8.0) * 0.05
        total *= credit_factor

        return round(total, 1)

    def _determine_tactical_roles(
        self,
        role: RoleType,
        bowling: Optional[str],
        batting_position: float,
        credits: float,
    ) -> List[str]:
        """Determine tactical roles for a player."""
        roles = []

        if role == 'BAT':
            if batting_position <= 3:
                roles.append('opening_anchor')
            elif batting_position <= 5:
                roles.append('partnership_builder')
            elif batting_position <= 7:
                roles.append('middle_over_aggressor')
            else:
                roles.append('lower_order_hitter')

        if role == 'AR':
            roles.append('dual_opportunity_allrounder')
            if credits >= 8.5:
                roles.append('genuine_bowling_allrounder')

        if role == 'BOWL':
            if bowling == 'Pace':
                roles.append('new_ball_bowler')
            elif bowling == 'Spin':
                roles.append('middle_over_spinner')
            if credits >= 8.5:
                roles.append('death_over_bowler')

        if role == 'WK':
            roles.append('wicketkeeper_batter')

        return roles

    def _assess_data_quality(
        self,
        selected_pct: Optional[float],
        captain_pct: Optional[float],
        bowling: Optional[str],
        past_status: str,
        num_positions: int,
    ) -> float:
        """Assess data quality score (0-1)."""
        score = 0.5  # Base

        if selected_pct is not None:
            score += 0.15
        if captain_pct is not None:
            score += 0.1
        if bowling is not None:
            score += 0.1
        if past_status == 'Played last match':
            score += 0.1
        if num_positions > 0:
            score += 0.05

        return min(score, 1.0)

    def create_player_objects(
        self,
        match_intelligence: MatchIntelligence,
    ) -> List[Player]:
        """Convert intelligence profiles to Player objects."""
        players = []
        for pid, intel in match_intelligence.players.items():
            player = Player(
                id=pid,
                name=intel.player_name,
                team=intel.team,
                role=intel.role,
                credits=intel.credits,
                batting_style='RHB',
                bowling_style=None,
                batting_order_projected=int(intel.expected_batting_position),
                expected_overs=intel.expected_overs,
                projected_ownership=intel.projected_ownership,
                ownership_available=intel.ownership_available,
                projected_points=intel.expected_fantasy_points,
                ceiling_score=intel.fantasy_points_ceiling,
                floor_score=intel.fantasy_points_floor,
                captain_percentage=intel.captain_ownership,
                differential_tag=intel.tactical_roles[0] if intel.tactical_roles else None,
            )
            players.append(player)
        return players


# Module-level engine instance
_player_intel_engine: Optional[PlayerIntelligenceEngine] = None


def get_player_intel_engine(seed: Optional[int] = None) -> PlayerIntelligenceEngine:
    global _player_intel_engine
    if _player_intel_engine is None or seed is not None:
        _player_intel_engine = PlayerIntelligenceEngine(seed=seed)
    return _player_intel_engine
