"""
Cricket Law Engine — T20 and ODI rules implementation.

Implements independent, versioned cricket rules for match simulation.
All rules are versioned and testable. No hardcoded player combinations.

Version: 1.0.0
Rules based on MCC Laws of Cricket and ICC Playing Conditions.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

CRICKET_LAW_ENGINE_VERSION = "1.0.0"


class MatchFormat(Enum):
    T20 = "T20"
    ODI = "ODI"
    TEST = "TEST"


class DeliveryResult(Enum):
    """Possible outcomes of a legal delivery."""
    DOT = "dot"
    ONE = "1"
    TWO = "2"
    THREE = "3"
    FOUR = "4"
    SIX = "6"
    WICKET = "wicket"


class ExtraType(Enum):
    WIDE = "wide"
    NO_BALL = "no_ball"
    BYE = "bye"
    LEG_BYE = "leg_bye"


class DismissalType(Enum):
    BOWLED = "bowled"
    CAUGHT = "caught"
    LBW = "lbw"
    RUN_OUT = "run_out"
    STUMPED = "stumped"
    HIT_WICKET = "hit_wicket"
    CAUGHT_AND_BOWLED = "caught_and_bowled"
    OBSTRUCTING_THE_FIELD = "obstructing_the_field"
    RETIRED_HURT = "retired_hurt"
    RETIRED_OUT = "retired_out"
    TIMED_OUT = "timed_out"
    HANDLED_THE_BALL = "handled_the_ball"


@dataclass
class FormatRules:
    """Rules for a specific cricket format."""
    format: MatchFormat
    max_overs: int
    balls_per_over: int
    max_overs_per_bowler: int
    max_balls_per_bowler: int
    max_wickets: int
    powerplay_overs: int
    powerplay_max_fielders_outside_30yd: int

    @property
    def max_legal_deliveries(self) -> int:
        return self.max_overs * self.balls_per_over

    @property
    def max_deliveries_per_bowler(self) -> int:
        return self.max_overs_per_bowler * self.balls_per_over


# Format rule definitions
T20_RULES = FormatRules(
    format=MatchFormat.T20,
    max_overs=20,
    balls_per_over=6,
    max_overs_per_bowler=4,
    max_balls_per_bowler=24,
    max_wickets=10,
    powerplay_overs=6,
    powerplay_max_fielders_outside_30yd=2,
)

ODI_RULES = FormatRules(
    format=MatchFormat.ODI,
    max_overs=50,
    balls_per_over=6,
    max_overs_per_bowler=10,
    max_balls_per_bowler=60,
    max_wickets=10,
    powerplay_overs=10,
    powerplay_max_fielders_outside_30yd=2,
)


@dataclass
class MatchState:
    """Complete state of a cricket match at any point."""
    format: MatchFormat
    rules: FormatRules
    innings: int = 1
    batting_team: str = ""
    bowling_team: str = ""
    striker: str = ""
    non_striker: str = ""
    current_bowler: str = ""
    previous_over_bowler: Optional[str] = None
    runs: int = 0
    wickets: int = 0
    legal_balls: int = 0
    over_number: int = 0
    ball_in_over: int = 0
    target: Optional[int] = None
    required_run_rate: float = 0.0
    current_run_rate: float = 0.0
    is_innings_complete: bool = False
    is_match_complete: bool = False
    winner: Optional[str] = None
    result_margin: Optional[str] = None
    free_hit: bool = False
    pitch_state: str = "neutral"
    weather_state: str = "neutral"

    # Delivery history for this innings
    delivery_history: List[Dict[str, Any]] = field(default_factory=list)

    # Bowler state: bowler_id -> {"overs": int, "balls": int, "maidens": int, "runs": int, "wickets": int, "wides": int, "no_balls": int}
    bowler_state: Dict[str, Dict[str, int]] = field(default_factory=dict)

    # Batter state: batter_id -> {"runs": int, "balls": int, "fours": int, "sixes": int, "dismissed": bool, "dismissal_type": Optional[str], "dismissal_by": Optional[str]}
    batter_state: Dict[str, Dict[str, Any]] = field(default_factory=dict)

    # Fall of wickets: list of (over, ball, batter_id, dismissal_type, bowler_id, fielder_id)
    fall_of_wickets: List[Dict[str, Any]] = field(default_factory=list)

    # Partnership state
    current_partnership_runs: int = 0
    current_partnership_balls: int = 0
    current_partnership_wickets: int = 0
    partnerships: List[Dict[str, Any]] = field(default_factory=list)

    @property
    def balls_remaining(self) -> int:
        return self.rules.max_legal_deliveries - self.legal_balls

    @property
    def overs_completed(self) -> float:
        return self.over_number + self.ball_in_over / 6.0

    @property
    def is_powerplay(self) -> bool:
        return self.over_number < self.rules.powerplay_overs

    @property
    def phase(self) -> str:
        if self.format == MatchFormat.T20:
            if self.over_number < 6:
                return "powerplay"
            elif self.over_number < 15:
                return "middle"
            else:
                return "death"
        elif self.format == MatchFormat.ODI:
            if self.over_number < 10:
                return "opening"
            elif self.over_number < 40:
                return "middle"
            else:
                return "death"
        return "middle"

    def get_bowler_balls_bowled(self, bowler_id: str) -> int:
        state = self.bowler_state.get(bowler_id, {})
        return state.get("balls", 0)

    def get_bowler_overs_bowled(self, bowler_id: str) -> float:
        balls = self.get_bowler_balls_bowled(bowler_id)
        return balls / 6.0

    def can_bowler_bowl(self, bowler_id: str) -> bool:
        """Check if a bowler is eligible to bowl the next over."""
        balls_bowled = self.get_bowler_balls_bowled(bowler_id)
        if balls_bowled >= self.rules.max_deliveries_per_bowler:
            return False
        if bowler_id == self.previous_over_bowler:
            return False  # No consecutive overs
        return True

    def get_eligible_bowlers(self, all_bowlers: List[str]) -> List[str]:
        """Get list of bowlers eligible to bowl the next over."""
        return [b for b in all_bowlers if self.can_bowler_bowl(b)]

    def is_batter_dismissed(self, batter_id: str) -> bool:
        state = self.batter_state.get(batter_id, {})
        return state.get("dismissed", False)

    def get_available_batters(self, all_batters: List[str]) -> List[str]:
        """Get batters who are not dismissed."""
        return [b for b in all_batters if not self.is_batter_dismissed(b)]

    def clone(self) -> "MatchState":
        """Deep copy of match state for simulation."""
        import copy
        return copy.deepcopy(self)


@dataclass
class DeliveryOutcome:
    """Result of a single delivery."""
    delivery_number: int
    over_number: int
    ball_in_over: int
    batter: str
    bowler: str
    non_striker: str
    result: DeliveryResult
    runs_scored: int
    extras: int = 0
    is_wide: bool = False
    is_no_ball: bool = False
    is_bye: bool = False
    is_leg_bye: bool = False
    is_wicket: bool = False
    dismissal_type: Optional[DismissalType] = None
    dismissed_batter: Optional[str] = None
    fielder: Optional[str] = None
    free_hit: bool = False
    next_free_hit: bool = False
    strike_rotated: bool = False
    match_state_after: Optional[MatchState] = None


class CricketLawEngine:
    """
    Cricket law enforcement and match state management.

    Version: 1.0.0
    Enforces T20/ODI rules for match simulation.
    """

    def __init__(self, format: MatchFormat = MatchFormat.T20):
        self.format = format
        self.rules = T20_RULES if format == MatchFormat.T20 else ODI_RULES
        self.version = CRICKET_LAW_ENGINE_VERSION

    def create_initial_state(
        self,
        batting_team: str,
        bowling_team: str,
        batters: List[str],
        bowlers: List[str],
        target: Optional[int] = None,
    ) -> MatchState:
        """Create initial match state."""
        state = MatchState(
            format=self.format,
            rules=self.rules,
            batting_team=batting_team,
            bowling_team=bowling_team,
            striker=batters[0] if batters else "",
            non_striker=batters[1] if len(batters) > 1 else "",
            target=target,
        )
        # Initialize bowler state
        for bowler in bowlers:
            state.bowler_state[bowler] = {
                "overs": 0, "balls": 0, "maidens": 0,
                "runs": 0, "wickets": 0, "wides": 0, "no_balls": 0,
            }
        # Initialize batter state
        for batter in batters:
            state.batter_state[batter] = {
                "runs": 0, "balls": 0, "fours": 0, "sixes": 0,
                "dismissed": False, "dismissal_type": None, "dismissal_by": None,
            }
        state.previous_over_bowler = None
        return state

    def apply_delivery(self, state: MatchState, outcome: DeliveryOutcome) -> MatchState:
        """
        Apply a delivery outcome to the match state, enforcing all cricket laws.

        Returns new MatchState with outcome applied.
        """
        new_state = state.clone()

        # Update legal ball count (wides and no-balls don't count as legal balls unless they result in wickets on free hit)
        if not outcome.is_wide and not outcome.is_no_ball:
            new_state.legal_balls += 1
            new_state.ball_in_over += 1

        # Update runs
        new_state.runs += outcome.runs_scored + outcome.extras

        # Update bowler state
        if outcome.bowler in new_state.bowler_state:
            bs = new_state.bowler_state[outcome.bowler]
            bs["balls"] += 1 if not outcome.is_wide and not outcome.is_no_ball else 0
            bs["runs"] += outcome.runs_scored
            if outcome.is_wide:
                bs["wides"] += 1
            if outcome.is_no_ball:
                bs["no_balls"] += 1
            if outcome.is_wicket and outcome.dismissal_type not in (DismissalType.RUN_OUT, DismissalType.OBSTRUCTING_THE_FIELD):
                bs["wickets"] += 1

        # Update batter state
        if outcome.batter in new_state.batter_state:
            bs = new_state.batter_state[outcome.batter]
            bs["balls"] += 1 if not outcome.is_wide and not outcome.is_no_ball else 0
            bs["runs"] += outcome.runs_scored
            if outcome.result == DeliveryResult.FOUR:
                bs["fours"] += 1
            if outcome.result == DeliveryResult.SIX:
                bs["sixes"] += 1

        # Handle wicket
        if outcome.is_wicket and outcome.dismissed_batter:
            new_state.wickets += 1
            if outcome.dismissed_batter in new_state.batter_state:
                new_state.batter_state[outcome.dismissed_batter]["dismissed"] = True
                new_state.batter_state[outcome.dismissed_batter]["dismissal_type"] = outcome.dismissal_type
                new_state.batter_state[outcome.dismissed_batter]["dismissal_by"] = outcome.bowler

            new_state.fall_of_wickets.append({
                "over": new_state.over_number,
                "ball": new_state.ball_in_over,
                "batter": outcome.dismissed_batter,
                "dismissal_type": outcome.dismissal_type.value if outcome.dismissal_type else None,
                "bowler": outcome.bowler,
                "fielder": outcome.fielder,
            })

            # Check if innings is all out
            if new_state.wickets >= new_state.rules.max_wickets:
                new_state.is_innings_complete = True

        # Handle strike rotation
        if outcome.strike_rotated and not outcome.is_wicket:
            new_state.striker, new_state.non_striker = new_state.non_striker, new_state.striker

        # End of over
        if new_state.ball_in_over >= new_state.rules.balls_per_over:
            new_state.over_number += 1
            new_state.ball_in_over = 0
            new_state.previous_over_bowler = outcome.bowler

            # Update bowler overs count
            if outcome.bowler in new_state.bowler_state:
                new_state.bowler_state[outcome.bowler]["overs"] = new_state.bowler_state[outcome.bowler]["balls"] // 6

        # Update run rates
        if new_state.legal_balls > 0:
            new_state.current_run_rate = (new_state.runs / new_state.legal_balls) * 6.0
            if new_state.target:
                runs_needed = new_state.target - new_state.runs
                balls_remaining = new_state.balls_remaining
                if balls_remaining > 0:
                    new_state.required_run_rate = (runs_needed / balls_remaining) * 6.0

        # Check chase completion
        if new_state.target and new_state.runs >= new_state.target:
            new_state.is_innings_complete = True
            new_state.is_match_complete = True
            new_state.winner = new_state.batting_team
            new_state.result_margin = f"{new_state.rules.max_wickets - new_state.wickets} wickets"

        # Check innings completion by over limit
        if new_state.over_number >= new_state.rules.max_overs:
            new_state.is_innings_complete = True
            if new_state.target and new_state.runs < new_state.target:
                new_state.is_match_complete = True
                new_state.winner = new_state.bowling_team
                new_state.result_margin = f"{new_state.target - new_state.runs} runs"

        # Store delivery in history
        new_state.delivery_history.append({
            "delivery_number": outcome.delivery_number,
            "over": outcome.over_number,
            "ball": outcome.ball_in_over,
            "batter": outcome.batter,
            "bowler": outcome.bowler,
            "result": outcome.result.value,
            "runs": outcome.runs_scored,
            "extras": outcome.extras,
            "is_wicket": outcome.is_wicket,
            "dismissal_type": outcome.dismissal_type.value if outcome.dismissal_type else None,
        })

        # Update partnership tracking
        if outcome.is_wicket and outcome.dismissed_batter:
            # End partnership
            new_state.partnerships.append({
                "batters": [new_state.striker, new_state.non_striker],
                "runs": new_state.current_partnership_runs,
                "balls": new_state.current_partnership_balls,
                "wickets": new_state.current_partnership_wickets,
            })
            new_state.current_partnership_runs = 0
            new_state.current_partnership_balls = 0
            new_state.current_partnership_wickets = 0
        else:
            new_state.current_partnership_runs += outcome.runs_scored + outcome.extras
            new_state.current_partnership_balls += 1

        # Set free hit for next delivery if no-ball
        new_state.free_hit = outcome.is_no_ball

        return new_state

    def get_phase_rules(self, over_number: int) -> Dict[str, Any]:
        """Get fielding restrictions and rules for a given over."""
        if self.format == MatchFormat.T20:
            if over_number < 6:
                return {"phase": "powerplay", "max_fielders_outside_30yd": 2}
            elif over_number < 15:
                return {"phase": "middle", "max_fielders_outside_30yd": 4}
            else:
                return {"phase": "death", "max_fielders_outside_30yd": 5}
        elif self.format == MatchFormat.ODI:
            if over_number < 10:
                return {"phase": "opening", "max_fielders_outside_30yd": 2}
            elif over_number < 40:
                return {"phase": "middle", "max_fielders_outside_30yd": 4}
            else:
                return {"phase": "death", "max_fielders_outside_30yd": 5}
        return {"phase": "middle", "max_fielders_outside_30yd": 4}


# Module-level engine instance
_law_engine: Optional[CricketLawEngine] = None


def get_law_engine(format: MatchFormat = MatchFormat.T20) -> CricketLawEngine:
    global _law_engine
    if _law_engine is None or _law_engine.format != format:
        _law_engine = CricketLawEngine(format)
    return _law_engine
