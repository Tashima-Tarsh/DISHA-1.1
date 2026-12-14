"""Point-in-time feature snapshots for a delivery candidate.

Saved phase columns mean prior-match phase history. They are deliberately frozen
within a match because the training generator used that contract. No future or
current-match outcome is silently introduced under a historical feature name.
"""
from dataclasses import dataclass, field
from typing import Mapping

from training.delivery_features import (batting_features, bowling_features, empty_matchup,
                                        empty_player_stat, matchup_features)


@dataclass
class MatchFeatureState:
    batter: str
    bowler: str
    venue_features: Mapping[str, float]
    team_features: Mapping[str, float]
    opponent_features: Mapping[str, float]
    toss_advantage: float
    historical_batter: dict = field(default_factory=empty_player_stat)
    historical_bowler: dict = field(default_factory=empty_player_stat)
    historical_matchup: dict = field(default_factory=empty_matchup)

    def snapshot(self, phase):
        if phase not in ("POWERPLAY", "MIDDLE", "DEATH"):
            raise ValueError("Unknown match phase")
        values = {"toss_advantage": float(self.toss_advantage)}
        values.update({"bat_" + k: v for k, v in batting_features(self.historical_batter, phase).items()})
        values.update({"bowl_" + k: v for k, v in bowling_features(self.historical_bowler, phase).items()})
        values.update({"matchup_" + k: v for k, v in matchup_features(self.historical_matchup).items()})
        values.update(self.venue_features)
        values.update(self.team_features)
        values.update(self.opponent_features)
        return values

    def clone(self):
        import copy
        return copy.deepcopy(self)


def delivery_snapshot(states, batter, bowler, phase):
    """Compose one row from the observed batter, actual bowler and matchup."""
    if batter not in states or bowler not in states:
        raise ValueError("Both delivery participants require pre-match feature state")
    batter_state, bowler_state = states[batter], states[bowler]
    if batter_state.batter != batter or bowler_state.bowler != bowler:
        raise ValueError("Participant identity and feature state do not match")
    # The shared context is supplied by the batting-side state. The bowler's
    # state contributes only its own bowling statistics and the pair matchup.
    context = batter_state.snapshot(phase)
    bowling = {k: v for k, v in bowler_state.snapshot(phase).items() if k.startswith("bowl_")}
    context.update(bowling)
    return context
