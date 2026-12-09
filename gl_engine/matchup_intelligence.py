"""Player matchup / battle intelligence bridge for the GL optimizer.

Connects PlayerBattlesMCPEngine head-to-head records to Player objects and
feeds matchup features into the CP-SAT optimizer as additional objective terms.

Design (ponytail):
- Build on existing PlayerBattlesMCPEngine and Player models
- No fabrication: missing matchups are reported as unavailable, never invented
- Bayesian shrinkage already applied by the battle engine (confidence_label)
- Matchup features are additive objective terms, not replacement for credits/roles
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional
import threading

from .models import Player
from .player_battles_mcp import BatterBowlerH2H, PlayerBattlesMCPEngine


@dataclass
class MatchupFeature:
    """Computed matchup feature for one (batter, bowler) pair."""

    batter_id: str
    batter_name: str
    bowler_id: str
    bowler_name: str
    bowling_style: str
    balls_faced: int
    runs_scored: int
    dismissals: int
    strike_rate: float
    dismissal_rate: float
    dot_ball_pct: float
    tactical_advantage: str
    confidence_label: str
    sample_size: int
    shrunk_strike_rate: float
    shrunk_dismissal_rate: float
    # Derived optimizer signals
    batter_advantage_score: float  # positive = batter favored, negative = bowler favored
    dismissal_risk: float          # 0..1, higher = more likely to be dismissed
    is_chalk: bool                 # batter is highly owned (avoid clumping)
    is_differential_gem: bool      # low ownership + decent differential score


@dataclass
class MatchupIntelligence:
    """Complete matchup intelligence for a match."""

    batter_features: dict[str, list[MatchupFeature]] = field(default_factory=dict)
    # keyed by batter_id -> list of MatchupFeature (vs each opposing bowler)
    bowler_features: dict[str, list[MatchupFeature]] = field(default_factory=dict)
    # keyed by bowler_id -> list of MatchupFeature (vs each opposing batter)
    data_provenance: dict[str, Any] = field(default_factory=dict)
    h2h_available: bool = False


class MatchupIntelligenceEngine:
    """Computes matchup features from PlayerBattlesMCPEngine H2H records."""

    def __init__(self, battle_engine: Optional[PlayerBattlesMCPEngine] = None):
        self.engine = battle_engine or PlayerBattlesMCPEngine()

    def compute_matchup_intelligence(
        self,
        players: list[Player],
        home_team: str,
        away_team: str,
        source: str = "player_battles_mcp",
    ) -> MatchupIntelligence:
        """Compute batter-vs-bowler matchup features for all cross-team pairs.

        Only cross-team matchups are computed (batter from one team vs bowlers
        from the opposing team). Same-team matchups are skipped.
        """
        home_players = [p for p in players if p.team == home_team]
        away_players = [p for p in players if p.team == away_team]

        batters = [p for p in home_players + away_players if p.role in ("BAT", "WK", "AR")]
        bowlers = [p for p in home_players + away_players if p.role in ("BOWL", "AR")]

        batter_features: dict[str, list[MatchupFeature]] = {}
        bowler_features: dict[str, list[MatchupFeature]] = {}

        h2h_count = 0
        for batter in batters:
            features: list[MatchupFeature] = []
            for bowler in bowlers:
                if batter.team == bowler.team:
                    continue  # same team, not a matchup
                h2h = self.engine.query_h2h_battle(batter.name, bowler.name)
                if h2h is None:
                    # No historical H2H evidence - report as unavailable, not fabricated
                    features.append(MatchupFeature(
                        batter_id=batter.id,
                        batter_name=batter.name,
                        bowler_id=bowler.id,
                        bowler_name=bowler.name,
                        bowling_style=bowler.bowling_style or "Unknown",
                        balls_faced=0,
                        runs_scored=0,
                        dismissals=0,
                        strike_rate=0.0,
                        dismissal_rate=0.0,
                        dot_ball_pct=0.0,
                        tactical_advantage="No H2H evidence",
                        confidence_label="PRIOR_ONLY",
                        sample_size=0,
                        shrunk_strike_rate=0.0,
                        shrunk_dismissal_rate=0.0,
                        batter_advantage_score=0.0,
                        dismissal_risk=0.0,
                        is_chalk=False,
                        is_differential_gem=False,
                    ))
                    continue

                h2h_count += 1
                # Batter advantage: positive when batter dominates bowler
                # Based on strike rate vs dismissal rate
                sr_advantage = h2h.shrunk_strike_rate - 130.0  # baseline T20 SR
                dismissal_penalty = h2h.shrunk_dismissal_rate * 100.0  # scale to points-like
                advantage_score = round(sr_advantage - dismissal_penalty, 2)

                # Dismissal risk: 0..1
                dismissal_risk = round(min(1.0, h2h.shrunk_dismissal_rate / 0.15), 3)

                features.append(MatchupFeature(
                    batter_id=batter.id,
                    batter_name=batter.name,
                    bowler_id=bowler.id,
                    bowler_name=bowler.name,
                    bowling_style=h2h.bowling_style,
                    balls_faced=h2h.balls_faced,
                    runs_scored=h2h.runs_scored,
                    dismissals=h2h.dismissals,
                    strike_rate=h2h.strike_rate,
                    dismissal_rate=h2h.dismissal_rate,
                    dot_ball_pct=h2h.dot_ball_pct,
                    tactical_advantage=h2h.tactical_advantage,
                    confidence_label=h2h.confidence_label,
                    sample_size=h2h.sample_size,
                    shrunk_strike_rate=h2h.shrunk_strike_rate,
                    shrunk_dismissal_rate=h2h.shrunk_dismissal_rate,
                    batter_advantage_score=advantage_score,
                    dismissal_risk=dismissal_risk,
                    is_chalk=batter.selection_pct >= 60.0,
                    is_differential_gem=(batter.selection_pct < 35.0 and advantage_score > 0),
                ))
                # Index by bowler too
                bowler_features.setdefault(bowler.id, []).append(features[-1])

            batter_features[batter.id] = features

        return MatchupIntelligence(
            batter_features=batter_features,
            bowler_features=bowler_features,
            data_provenance={
                "source": source,
                "engine": "PlayerBattlesMCPEngine",
                "h2h_records_found": h2h_count,
                "total_cross_team_pairs": len(batters) * len(bowlers),
                "generated_at": datetime.now(timezone.utc).isoformat(),
            },
            h2h_available=h2h_count > 0,
        )

    def batter_matchup_summary(self, intelligence: MatchupIntelligence,
                               batter_id: str) -> dict[str, Any]:
        """Summary of all matchup features for one batter."""
        features = intelligence.batter_features.get(batter_id, [])
        if not features:
            return {"batter_id": batter_id, "matchups": [], "summary": "No matchup data"}

        avg_advantage = sum(f.batter_advantage_score for f in features) / len(features)
        max_dismissal_risk = max(f.dismissal_risk for f in features)
        total_balls = sum(f.balls_faced for f in features)
        total_dismissals = sum(f.dismissals for f in features)

        bowler_dominance = [f for f in features
                            if "Bowler Dominant" in f.tactical_advantage]
        batter_dominance = [f for f in features
                            if "Batter Dominant" in f.tactical_advantage]

        return {
            "batter_id": batter_id,
            "num_matchups": len(features),
            "total_balls_faced": total_balls,
            "total_dismissals": total_dismissals,
            "avg_advantage_score": round(avg_advantage, 2),
            "max_dismissal_risk": max_dismissal_risk,
            "bowler_dominant_count": len(bowler_dominance),
            "batter_dominant_count": len(batter_dominance),
            "nemesis_bowlers": [
                {"bowler": f.bowler_name, "style": f.bowling_style,
                 "dismissals": f.dismissals, "balls": f.balls_faced,
                 "sr": f.strike_rate, "advantage": f.tactical_advantage}
                for f in bowler_dominance
            ],
            "exploitable_bowlers": [
                {"bowler": f.bowler_name, "style": f.bowling_style,
                 "sr": f.strike_rate, "advantage": f.tactical_advantage,
                 "advantage_score": f.batter_advantage_score}
                for f in batter_dominance
            ],
            "summary": (
                f"{len(batter_dominance)} bowler(s) exploited, "
                f"{len(bowler_dominance)} bowler(s) pose dismissal risk"
            ) if bowler_dominance or batter_dominance
            else "No strong H2H signal",
        }

    def bowler_matchup_summary(self, intelligence: MatchupIntelligence,
                               bowler_id: str) -> dict[str, Any]:
        """Summary of all matchup features for one bowler."""
        features = intelligence.bowler_features.get(bowler_id, [])
        if not features:
            return {"bowler_id": bowler_id, "matchups": [], "summary": "No matchup data"}

        total_balls = sum(f.balls_faced for f in features)
        total_dismissals = sum(f.dismissals for f in features)
        dismissal_rate = round(total_dismissals / max(1, total_balls), 3) if total_balls else 0.0

        return {
            "bowler_id": bowler_id,
            "num_matchups": len(features),
            "total_balls_bowled": total_balls,
            "total_dismissals": total_dismissals,
            "dismissal_rate": dismissal_rate,
            "batters_dismissed": [
                {"batter": f.batter_name, "dismissals": f.dismissals,
                 "balls": f.balls_faced, "sr": f.strike_rate}
                for f in features if f.dismissals > 0
            ],
            "summary": (
                f"{total_dismissals} dismissals in {total_balls} balls "
                f"against {len(features)} opposing batters"
            ) if total_dismissals > 0
            else "No dismissals recorded in H2H data",
        }


_matchup_engine_instance: Optional[MatchupIntelligenceEngine] = None
_matchup_engine_lock = threading.Lock()


def get_matchup_engine() -> MatchupIntelligenceEngine:
    global _matchup_engine_instance
    with _matchup_engine_lock:
        if _matchup_engine_instance is None:
            _matchup_engine_instance = MatchupIntelligenceEngine()
        return _matchup_engine_instance
