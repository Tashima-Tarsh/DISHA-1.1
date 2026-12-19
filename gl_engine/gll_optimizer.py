"""
Joint Grand League Optimization Engine for DISHA 1.1.

Combines CP-SAT constraint programming with Sample Average Approximation (SAA)
to compare candidate XI + Captain/Vice-Captain score tails. No contest-rank
probability is available without observed opponents.

Key components:
1. CP-SAT feasible region generation (respects all fantasy platform rules)
2. Sample Average Approximation over Monte Carlo scenarios
3. Joint optimization of XI + C/VC (not sequential)
4. Counterfactual analysis for player exclusion/explanation
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

import math
import numpy as np
from ortools.sat.python import cp_model



@dataclass
class CandidateLineup:
    """A candidate Grand League lineup with full evaluation."""
    player_ids: List[str]
    captain_id: str
    vice_captain_id: str
    total_credits: float
    role_composition: Dict[str, int]
    team_distribution: Dict[str, int]

    # Evaluation metrics
    expected_fantasy_points: float
    fantasy_points_std: float
    fantasy_points_p10: float
    fantasy_points_p50: float
    fantasy_points_p90: float
    fantasy_points_p99: float

    # Tournament metrics
    sole_rank_one_probability: Optional[float]
    tied_first_probability: Optional[float]
    top_point_one_probability: Optional[float]
    top_one_percent_probability: Optional[float]
    expected_rank: Optional[float]
    duplication_probability: Optional[float]

    # Selection rationale
    selection_rationale: str
    captaincy_rationale: str
    vice_captaincy_rationale: str
    excluded_players: List[Dict[str, Any]]  # Popular players excluded with reasons

    # Model uncertainty
    model_uncertainty: Optional[float]
    data_completeness: Optional[float]

    # Fingerprint
    lineup_fingerprint: str

    @property
    def is_valid(self) -> bool:
        return len(self.player_ids) == 11 and self.captain_id != self.vice_captain_id


@dataclass
class OptimizationResult:
    """Final optimization result with exactly one recommended lineup."""
    match_id: str
    recommended_lineup: CandidateLineup
    all_candidates: List[CandidateLineup]
    optimization_method: str
    num_candidates_evaluated: int
    num_scenarios: int
    solve_time_seconds: float

    # Counterfactual analysis
    counterfactual_analysis: Dict[str, Any]

    # Model metadata
    model_version: str
    simulation_version: str
    evidence_timestamp: str

    # Limitations
    limitations: List[str]
    data_completeness: float


class JointGrandLeagueOptimizer:
    """
    Joint optimization engine for Grand League XI + C/VC selection.

    Uses CP-SAT for feasible region generation + Sample Average Approximation
    over Monte Carlo scenarios for nonlinear tournament evaluation.

    Objective: compare model-conditional score tails (not contest rank).
    """

    def __init__(self, seed: Optional[int] = None):
        import random
        self.rng = random.Random(seed)
        self.version = "1.0.0"

    def optimize(
        self,
        match_intelligence: Any,
        ownership_field: Any,
        correlation_matrix: Any,
        simulation_results: List[Any],
        credit_cap: float = 84.0,
        num_candidates: int = 100,
        num_final_evaluations: int = 20,
    ) -> OptimizationResult:
        raise ValueError('Legacy heuristic optimizer retired; use the joint matchday engine with explicit contest rules and saved scenario evidence')

    def _evaluate_single_lineup(
        self,
        candidate: Dict[str, Any],
        match_intelligence: Any,
        ownership_field: Any,
        correlation_matrix: Any,
        simulation_results: List[Any],
        credit_cap: float = 84.0,
    ) -> Optional[CandidateLineup]:
        """Evaluate a single candidate lineup across all scenarios."""
        player_ids = candidate['player_ids']
        cap_id = candidate['captain_id']
        vc_id = candidate['vice_captain_id']

        player_map = {p.player_id: p for p in match_intelligence.players.values()}

        # Validate
        if len(player_ids) != 11 or len(set(player_ids)) != 11 or not set(player_ids) <= set(player_map):
            return None
        if cap_id not in player_ids or vc_id not in player_ids:
            return None
        if cap_id == vc_id:
            return None

        # Calculate credits
        total_credits = sum(float(player_map[pid].credits) for pid in player_ids)
        if not 79.0 <= total_credits <= credit_cap + 1e-9:
            return None

        # Role composition
        role_comp = {'WK': 0, 'BAT': 0, 'AR': 0, 'BOWL': 0}
        team_dist = {}
        for pid in player_ids:
            p = player_map[pid]
            role_comp[p.role] = role_comp.get(p.role, 0) + 1
            team_dist[p.team] = team_dist.get(p.team, 0) + 1

        if len(team_dist) != 2 or max(team_dist.values()) > 7:
            return None

        # Validate role constraints
        if role_comp.get('WK', 0) < 1 or role_comp.get('WK', 0) > 2:
            return None
        if role_comp.get('BAT', 0) < 3 or role_comp.get('BAT', 0) > 5:
            return None
        if role_comp.get('AR', 0) < 1 or role_comp.get('AR', 0) > 4:
            return None
        if role_comp.get('BOWL', 0) < 3 or role_comp.get('BOWL', 0) > 5:
            return None

        # Evaluate across simulation scenarios
        scenario_scores = []
        for sim in simulation_results:
            # Get fantasy points for each player in this simulation
            sim_player_stats = sim.player_stats if hasattr(sim, 'player_stats') else {}

            lineup_fp = 0.0
            for pid in player_ids:
                pstat = sim_player_stats.get(pid)
                if not isinstance(pstat, dict) or 'fantasy_points' not in pstat:
                    return None
                fp = float(pstat['fantasy_points'])
                if not math.isfinite(fp):
                    return None

                # Apply captain/vice-captain multipliers
                if pid == cap_id:
                    fp *= 2.0
                elif pid == vc_id:
                    fp *= 1.5

                lineup_fp += fp

            scenario_scores.append(lineup_fp)

        if not scenario_scores:
            return None

        scenario_scores = np.array(scenario_scores)

        # Calculate statistics
        mean_fp = float(np.mean(scenario_scores))
        std_fp = float(np.std(scenario_scores))
        p10 = float(np.percentile(scenario_scores, 10))
        p50 = float(np.percentile(scenario_scores, 50))
        p90 = float(np.percentile(scenario_scores, 90))
        p99 = float(np.percentile(scenario_scores, 99))

        # Reject self-referential competitor distributions and fabricated duplication.
        # The observed-entry rank engine is the only source of conditional rank metrics.

        # Selection rationale
        rationale_parts = []
        for pid in player_ids:
            p = player_map[pid]
            oi = ownership_field.players.get(pid) if hasattr(ownership_field, 'players') else None
            own = oi.projected_ownership if oi else None
            rationale_parts.append(f"{p.player_name} ({p.role}, {p.credits}cr, {str(own)+'% owned' if own is not None else 'ownership unavailable'})")

        selection_rationale = (
            f"Selected {len(player_ids)} players totaling {total_credits:.1f} credits. "
            f"Key players: {', '.join(rationale_parts[:5])}. "
            f"Role composition: {role_comp}. Team split: {team_dist}."
        )

        # Captaincy rationale
        cap_player = player_map[cap_id]
        vc_player = player_map[vc_id]
        cap_oi = ownership_field.players.get(cap_id) if hasattr(ownership_field, 'players') else None
        vc_oi = ownership_field.players.get(vc_id) if hasattr(ownership_field, 'players') else None

        captaincy_rationale = (
            f"Captain: {cap_player.player_name} ({cap_player.role}, {cap_player.credits}cr, "
            f"C ownership not independently verified). "
            f"Selected for high ceiling ({cap_player.fantasy_points_ceiling}) in the candidate score distribution."
        )

        vice_captaincy_rationale = (
            f"Vice-captain: {vc_player.player_name} ({vc_player.role}, {vc_player.credits}cr, "
            f"VC ownership not independently verified). "
            f"Complementary to captain, provides coverage in different match scenarios."
        )

        # Excluded popular players
        excluded = []
        all_player_ids = set(player_map.keys())
        selected_set = set(player_ids)
        for pid in sorted(all_player_ids - selected_set, key=lambda p: -float(player_map[p].fantasy_points_ceiling)):
            p = player_map[pid]
            oi = ownership_field.players.get(pid) if hasattr(ownership_field, 'players') else None
            own = oi.projected_ownership if oi else None
            if own is not None and own > 30.0:  # Only explain exclusion of popular players
                excluded.append({
                    'player_id': pid,
                    'player_name': p.player_name,
                    'role': p.role,
                    'credits': p.credits,
                    'ownership': own,
                    'reason': f"Excluded: {own:.1f}% owned but lower ceiling ({p.fantasy_points_ceiling}) than selected alternatives",
                })

        # Fingerprint
        import hashlib
        fingerprint_str = f"{','.join(sorted(player_ids))}|{cap_id}|{vc_id}"
        fingerprint = hashlib.md5(fingerprint_str.encode()).hexdigest()[:12]

        # Model uncertainty
        model_uncertainty = None
        if hasattr(match_intelligence, 'data_quality'):
            model_uncertainty = 1.0 - match_intelligence.data_quality

        # Data completeness
        data_completeness = getattr(match_intelligence, 'data_quality', None)

        return CandidateLineup(
            player_ids=player_ids,
            captain_id=cap_id,
            vice_captain_id=vc_id,
            total_credits=round(total_credits, 1),
            role_composition=role_comp,
            team_distribution=team_dist,
            expected_fantasy_points=round(mean_fp, 1),
            fantasy_points_std=round(std_fp, 1),
            fantasy_points_p10=round(p10, 1),
            fantasy_points_p50=round(p50, 1),
            fantasy_points_p90=round(p90, 1),
            fantasy_points_p99=round(p99, 1),
            sole_rank_one_probability=None,
            tied_first_probability=None,
            top_point_one_probability=None,
            top_one_percent_probability=None,
            expected_rank=None,
            duplication_probability=None,
            selection_rationale=selection_rationale,
            captaincy_rationale=captaincy_rationale,
            vice_captaincy_rationale=vice_captaincy_rationale,
            excluded_players=excluded[:10],  # Top 10 excluded
            model_uncertainty=round(model_uncertainty, 2) if model_uncertainty is not None else None,
            data_completeness=round(data_completeness, 2) if data_completeness is not None else None,
            lineup_fingerprint=fingerprint,
        )

_gll_optimizer = None


def get_gll_optimizer(seed: Optional[int] = None) -> JointGrandLeagueOptimizer:
    global _gll_optimizer
    if _gll_optimizer is None or seed is not None:
        _gll_optimizer = JointGrandLeagueOptimizer(seed=seed)
    return _gll_optimizer
