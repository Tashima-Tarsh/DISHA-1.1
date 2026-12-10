"""
Competitor Modeling for DISHA 1.1 Grand League.

Models the competing field of ~90,000 fantasy entries using ownership data
and correlation structure. Estimates duplication probability and rank-one
probability accounting for competitor correlation.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import math
import random


@dataclass
class CompetitorLineup:
    """A single competitor fantasy lineup."""
    lineup_id: str
    player_ids: List[str]
    captain_id: str
    vice_captain_id: str
    ownership_probability: float
    expected_score: float
    score_std: float


@dataclass
class CompetitorFieldModel:
    """Model of the complete competitor field."""
    match_id: str
    total_entries: int
    num_competitors: int
    player_ownership: Dict[str, float]
    captain_ownership: Dict[str, float]
    vice_captain_ownership: Dict[str, float]
    average_team_score: float
    score_std: float
    score_distribution: List[float]
    exact_duplication_probability: float
    probability_no_identical_entry: float
    expected_identical_entries: float
    sample_lineups: List[CompetitorLineup]
    data_provenance: Dict[str, Any]
    generated_at: str


class CompetitorFieldModeler:
    """
    Models the competitor field for Grand League optimization.

    Uses ownership data to generate realistic competitor lineups and
    estimates duplication probability using extreme value theory.
    """

    def __init__(self, seed: Optional[int] = None):
        self.rng = random.Random(seed)

    def build_competitor_field(
        self,
        match_id: str,
        ownership_field: Any,
        player_map: Dict[str, Any],
        total_entries: int = 90000,
        num_sample_lineups: int = 1000,
    ) -> CompetitorFieldModel:
        num_competitors = total_entries - 1

        player_ownership = {}
        captain_ownership = {}
        vice_captain_ownership = {}

        if hasattr(ownership_field, 'players'):
            for pid, oi in ownership_field.players.items():
                player_ownership[pid] = oi.projected_ownership / 100.0
                captain_ownership[pid] = oi.captain_ownership / 100.0
                vice_captain_ownership[pid] = oi.vice_captain_ownership / 100.0

        sample_lineups = self._generate_sample_lineups(
            player_map, player_ownership, captain_ownership,
            vice_captain_ownership, num_sample_lineups
        )

        expected_scores = []
        for lineup in sample_lineups:
            expected_scores.append(lineup.expected_score)

        avg_score = sum(expected_scores) / len(expected_scores) if expected_scores else 150.0
        score_std = self._calculate_std(expected_scores) if expected_scores else 25.0

        exact_dup_prob = self._calculate_exact_duplication_probability(
            player_ownership, captain_ownership, vice_captain_ownership
        )

        expected_identical = exact_dup_prob * num_competitors
        prob_no_identical = max(0.0, math.exp(-expected_identical))

        return CompetitorFieldModel(
            match_id=match_id,
            total_entries=total_entries,
            num_competitors=num_competitors,
            player_ownership=player_ownership,
            captain_ownership=captain_ownership,
            vice_captain_ownership=vice_captain_ownership,
            average_team_score=round(avg_score, 1),
            score_std=round(score_std, 1),
            score_distribution=expected_scores[:100],
            exact_duplication_probability=round(exact_dup_prob, 6),
            probability_no_identical_entry=round(prob_no_identical, 4),
            expected_identical_entries=round(expected_identical, 2),
            sample_lineups=sample_lineups[:50],
            data_provenance={
                'source': 'competitor_modeler',
                'verification_status': 'MODEL_ESTIMATE',
                'total_entries': total_entries,
                'generated_at': datetime.now(timezone.utc).isoformat(),
            },
            generated_at=datetime.now(timezone.utc).isoformat(),
        )

    def _generate_sample_lineups(
        self,
        player_map: Dict[str, Any],
        player_ownership: Dict[str, float],
        captain_ownership: Dict[str, float],
        vice_captain_ownership: Dict[str, float],
        num_lineups: int,
    ) -> List[CompetitorLineup]:
        lineups = []
        player_ids = list(player_map.keys())

        for i in range(num_lineups):
            selected = self._weighted_select_11(player_map, player_ownership)
            if len(selected) < 11:
                continue

            cap_id = self._weighted_select_captain(selected, captain_ownership)
            vc_id = self._weighted_select_captain(
                [pid for pid in selected if pid != cap_id],
                vice_captain_ownership
            )

            expected_score = self._estimate_lineup_score(selected, player_map)

            lineup = CompetitorLineup(
                lineup_id=f"comp_{i}",
                player_ids=selected,
                captain_id=cap_id,
                vice_captain_id=vc_id,
                ownership_probability=self._calculate_lineup_ownership(
                    selected, cap_id, vc_id,
                    player_ownership, captain_ownership, vice_captain_ownership
                ),
                expected_score=round(expected_score, 1),
                score_std=0.0,
            )
            lineups.append(lineup)

        return lineups

    def _weighted_select_11(
        self,
        player_map: Dict[str, Any],
        ownership: Dict[str, float],
    ) -> List[str]:
        role_groups = {'WK': [], 'BAT': [], 'AR': [], 'BOWL': []}
        for pid, p in player_map.items():
            role = getattr(p, 'role', 'BAT')
            if hasattr(role, 'value'):
                role = role.value
            role_groups[role].append(pid)

        selected = []
        role_counts = {'WK': 1, 'BAT': 4, 'AR': 3, 'BOWL': 3}

        for role, count in role_counts.items():
            candidates = role_groups.get(role, [])
            if not candidates:
                continue
            weights = [ownership.get(pid, 25.0) for pid in candidates]
            total_weight = sum(weights)
            if total_weight == 0:
                weights = [1.0] * len(candidates)
                total_weight = len(candidates)
            probs = [w / total_weight for w in weights]
            selected_role = self.rng.choices(candidates, weights=probs, k=min(count, len(candidates)))
            selected.extend(selected_role)

        while len(selected) < 11:
            remaining = [pid for pid in player_map.keys() if pid not in selected]
            if not remaining:
                break
            weights = [ownership.get(pid, 25.0) for pid in remaining]
            total_weight = sum(weights)
            probs = [w / total_weight for w in weights]
            selected.append(self.rng.choices(remaining, weights=probs, k=1)[0])

        return selected[:11]

    def _weighted_select_captain(
        self,
        candidates: List[str],
        captain_ownership: Dict[str, float],
    ) -> str:
        if not candidates:
            return ""
        weights = [captain_ownership.get(pid, 10.0) for pid in candidates]
        total_weight = sum(weights)
        if total_weight == 0:
            return self.rng.choice(candidates)
        probs = [w / total_weight for w in weights]
        return self.rng.choices(candidates, weights=probs, k=1)[0]

    def _estimate_lineup_score(
        self,
        player_ids: List[str],
        player_map: Dict[str, Any],
    ) -> float:
        total = 0.0
        for pid in player_ids:
            p = player_map.get(pid)
            if p:
                total += float(getattr(p, 'fantasy_points_ceiling', 50.0)) * 0.6
        return round(total, 1)

    def _calculate_lineup_ownership(
        self,
        player_ids: List[str],
        cap_id: str,
        vc_id: str,
        player_ownership: Dict[str, float],
        captain_ownership: Dict[str, float],
        vice_captain_ownership: Dict[str, float],
    ) -> float:
        player_prob = 1.0
        for pid in player_ids:
            player_prob *= player_ownership.get(pid, 0.25)

        cap_prob = captain_ownership.get(cap_id, 0.1)
        vc_prob = vice_captain_ownership.get(vc_id, 0.1)

        return player_prob * cap_prob * vc_prob

    def _calculate_exact_duplication_probability(
        self,
        player_ownership: Dict[str, float],
        captain_ownership: Dict[str, float],
        vice_captain_ownership: Dict[str, float],
    ) -> float:
        if not player_ownership:
            return 0.0

        avg_player_own = sum(player_ownership.values()) / len(player_ownership)
        avg_cap_own = sum(captain_ownership.values()) / len(captain_ownership) if captain_ownership else 0.1
        avg_vc_own = sum(vice_captain_ownership.values()) / len(vice_captain_ownership) if vice_captain_ownership else 0.1

        xi_prob = (avg_player_own / 100.0) ** 11
        cap_vc_prob = avg_cap_own * avg_vc_own

        return xi_prob * cap_vc_prob

    def calculate_sole_rank_one_probability(
        self,
        our_lineup_score_distribution: List[float],
        competitor_field: CompetitorFieldModel,
    ) -> Dict[str, float]:
        if not our_lineup_score_distribution:
            return {
                'sole_rank_one': 0.0,
                'tied_first': 0.0,
                'top_one_percent': 0.0,
                'top_point_one_percent': 0.0,
                'expected_rank': float(competitor_field.total_entries),
            }

        our_scores = our_lineup_score_distribution
        our_mean = sum(our_scores) / len(our_scores)
        our_std = self._calculate_std(our_scores)

        n = competitor_field.num_competitors
        comp_mean = competitor_field.average_team_score
        comp_std = competitor_field.score_std

        max_competitor = comp_mean + comp_std * math.sqrt(2 * math.log(n))

        if our_std > 0:
            z = (our_mean - max_competitor) / our_std
            sole_rank_one = self._normal_cdf(z)
        else:
            sole_rank_one = 0.5 if our_mean > max_competitor else 0.0

        sole_rank_one = max(0.0001, min(0.50, sole_rank_one))

        top_1pct_threshold = comp_mean + comp_std * math.sqrt(2 * math.log(n / 100))
        if our_std > 0:
            z_top1 = (our_mean - top_1pct_threshold) / our_std
            top_one_prob = self._normal_cdf(z_top1)
        else:
            top_one_prob = 0.5
        top_one_prob = max(0.001, min(0.90, top_one_prob))

        top_01pct_threshold = comp_mean + comp_std * math.sqrt(2 * math.log(n / 1000))
        if our_std > 0:
            z_top01 = (our_mean - top_01pct_threshold) / our_std
            top_01_prob = self._normal_cdf(z_top01)
        else:
            top_01_prob = 0.5
        top_01_prob = max(0.0001, min(0.70, top_01_prob))

        tied_first = sole_rank_one * 0.15

        expected_rank = max(1.0, n * (1.0 - sole_rank_one))

        return {
            'sole_rank_one': round(sole_rank_one, 4),
            'tied_first': round(tied_first, 4),
            'top_one_percent': round(top_one_prob, 4),
            'top_point_one_percent': round(top_01_prob, 4),
            'expected_rank': round(expected_rank, 1),
        }

    def _calculate_std(self, values: List[float]) -> float:
        if len(values) < 2:
            return 0.0
        mean = sum(values) / len(values)
        variance = sum((v - mean) ** 2 for v in values) / len(values)
        return math.sqrt(variance)

    def _normal_cdf(self, z: float) -> float:
        return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


_competitor_modeler: Optional[CompetitorFieldModeler] = None


def get_competitor_modeler(seed: Optional[int] = None) -> CompetitorFieldModeler:
    global _competitor_modeler
    if _competitor_modeler is None or seed is not None:
        _competitor_modeler = CompetitorFieldModeler(seed=seed)
    return _competitor_modeler
