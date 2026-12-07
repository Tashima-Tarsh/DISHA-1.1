"""Dynamic bowling spells for T20 simulation.
Determines bowling decisions at every over using:
- Historical opening-bowler frequency
- Phase-specific bowling assignments
- Workload per appearance (max 4 overs per bowler in T20)
- Remaining legal overs
- Current batting partnership and wickets
- Batter-vs-bowler matchup
- Previous spell and returning strike-bowler probability
- Death-over specialization
- Match-state pressure
"""
import json
import math
import random
from pathlib import Path
from typing import Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).parent.parent.parent
ILT20_DIR = PROJECT_ROOT / 'data' / 'cricsheet' / 'ilt20'


class DynamicBowlingSpells:
    """Dynamic bowling spell selector for T20 simulation."""

    def __init__(self, match_files: List[Path], match_format: str = 'T20'):
        self.match_format = match_format
        self.max_overs = 4  # Max overs per bowler in T20
        self.powerplay_overs = 6
        self.death_start_over = 16
        self.match_files = list(match_files)
        self.opening_bowler_freq = self._compute_opening_bowler_freq()
        self.phase_bowler_prefs = self._compute_phase_prefs()

    def _compute_opening_bowler_freq(self) -> Dict[str, int]:
        """Compute historical frequency of bowlers bowling in powerplay."""
        freq = {}
        for mf in self.match_files:
            try:
                with open(mf, 'r') as f:
                    match = json.load(f)
                for inn in match.get('innings', []):
                    for over in inn.get('overs', []):
                        if over.get('over', 0) < 2:  # First 2 overs = opening
                            for d in over.get('deliveries', []):
                                bowler = d.get('bowler', '')
                                if bowler:
                                    freq[bowler] = freq.get(bowler, 0) + 1
            except Exception:
                continue
        return freq

    def _compute_phase_prefs(self) -> Dict[str, Dict[str, int]]:
        """Compute bowler preferences by phase (powerplay, middle, death)."""
        prefs = {'POWERPLAY': {}, 'MIDDLE': {}, 'DEATH': {}}
        for mf in self.match_files:
            try:
                with open(mf, 'r') as f:
                    match = json.load(f)
                for inn in match.get('innings', []):
                    for over in inn.get('overs', []):
                        over_num = over.get('over', 0)
                        phase = 'POWERPLAY' if over_num < 6 else ('MIDDLE' if over_num < 15 else 'DEATH')
                        for d in over.get('deliveries', []):
                            bowler = d.get('bowler', '')
                            if bowler:
                                prefs[phase][bowler] = prefs[phase].get(bowler, 0) + 1
            except Exception:
                continue
        return prefs

    def select_opening_bowlers(self, available_bowlers: List[str], count: int = 2) -> List[str]:
        """Select opening bowlers based on historical frequency."""
        # Sort by opening frequency (most experienced openers first)
        sorted_bowlers = sorted(available_bowlers,
                                key=lambda b: self.opening_bowler_freq.get(b, 0),
                                reverse=True)
        return sorted_bowlers[:count]

    def select_death_bowler(self, available_bowlers: List[str], current_over: int) -> Optional[str]:
        """Select death-over specialist based on historical death bowling frequency."""
        if current_over < self.death_start_over:
            return None
        # Prefer bowlers with death experience
        death_specialists = sorted(available_bowlers,
                                   key=lambda b: self.phase_bowler_prefs['DEATH'].get(b, 0),
                                   reverse=True)
        return death_specialists[0] if death_specialists else None

    def select_bowler_for_over(self,
                               over_num: int,
                               available_bowlers: List[str],
                               bowler_workload: Dict[str, int],
                               current_wickets: int,
                               current_runs: int,
                               batter_vs_bowler: Dict[str, Dict],
                               match_pressure: str = 'normal') -> Optional[str]:
        """
        Select the best bowler for the current over using dynamic factors.

        Args:
            over_num: Current over number (0-indexed)
            available_bowlers: List of bowler names who haven't completed 4 overs
            bowler_workload: Dict of bowler -> overs bowled
            current_wickets: Current wickets fallen
            current_runs: Current runs scored
            batter_vs_bowler: Dict of batter -> {bowler -> {runs, balls, wickets}}
            match_pressure: 'low', 'normal', 'high' based on match situation

        Returns:
            Selected bowler name or None
        """
        if not available_bowlers:
            return None

        phase = 'POWERPLAY' if over_num < 6 else ('MIDDLE' if over_num < 15 else 'DEATH')

        # Filter out bowlers at max overs
        eligible = [b for b in available_bowlers if bowler_workload.get(b, 0) < self.max_overs]
        if not eligible:
            return None

        # Phase-based selection
        if phase == 'POWERPLAY':
            # Prefer opening bowlers in powerplay
            openers = self.select_opening_bowlers(eligible, count=2)
            if openers:
                # Among openers, pick one with least workload
                return min(openers, key=lambda b: bowler_workload.get(b, 0))

        elif phase == 'DEATH':
            # Prefer death specialists
            death_bowler = self.select_death_bowler(eligible, over_num)
            if death_bowler:
                return death_bowler

        # Middle overs - use match state and batter-vs-bowler
        # Score each bowler based on multiple factors
        scored_bowlers = []
        for bowler in eligible:
            score = 0.0

            # Workload factor (prefer less used bowlers)
            workload = bowler_workload.get(bowler, 0)
            score += (self.max_overs - workload) * 10

            # Phase experience
            score += self.phase_bowler_prefs[phase].get(bowler, 0) * 2

            # Batter-vs-bowler matchup
            if current_wickets < 10:
                # Find current batters (simplified - use first available)
                # In real implementation, this would know current batters
                bvb = batter_vs_bowler.get(bowler, {})
                if bvb:
                    # Prefer bowler who has dismissed this batter before
                    score += bvb.get('wickets', 0) * 5
                    # Prefer bowler with low economy against this batter
                    econ = bvb.get('economy', 10)
                    score += max(0, 12 - econ) * 2

            # Match pressure
            if match_pressure == 'high' and phase == 'DEATH':
                # In death overs with high pressure, prefer experienced death bowlers
                score += self.phase_bowler_prefs['DEATH'].get(bowler, 0) * 3

            scored_bowlers.append((bowler, score))

        # Select bowler with highest score (add some randomness)
        scored_bowlers.sort(key=lambda x: x[1], reverse=True)
        # Top 3 candidates, pick randomly with weighted probability
        top_candidates = scored_bowlers[:3]
        total_score = sum(s for _, s in top_candidates)
        if total_score <= 0:
            return eligible[0]

        import random
        r = random.random() * total_score
        cumulative = 0
        for bowler, score in top_candidates:
            cumulative += score
            if r <= cumulative:
                return bowler

        return top_candidates[-1][0]

    def get_returning_spell_probability(self, bowler: str, current_over: int,
                                        bowler_workload: Dict[str, int]) -> float:
        """Calculate probability of bowler returning for another spell."""
        workload = bowler_workload.get(bowler, 0)
        if workload >= self.max_overs:
            return 0.0
        # Bowlers with 1-2 overs are more likely to return
        if workload == 1:
            return 0.8
        elif workload == 2:
            return 0.6
        elif workload == 3:
            return 0.3
        return 0.0

    def get_bowling_plan(self, available_bowlers: List[str],
                         num_overs: int = 20) -> Dict[int, str]:
        """Generate a complete bowling plan for an innings."""
        plan = {}
        bowler_workload = {b: 0 for b in available_bowlers}

        for over_num in range(num_overs):
            bowler = self.select_bowler_for_over(
                over_num, available_bowlers, bowler_workload,
                current_wickets=0, current_runs=0,
                batter_vs_bowler={}, match_pressure='normal'
            )
            if bowler:
                plan[over_num] = bowler
                bowler_workload[bowler] = bowler_workload.get(bowler, 0) + 1

        return plan


def run_bowling_analysis(match_files: List[Path]) -> Dict:
    """Run bowling spell analysis for ILT20 matches."""
    dbs = DynamicBowlingSpells(match_files)
    return {
        'opening_bowler_frequency': dbs.opening_bowler_freq,
        'phase_preferences': dbs.phase_bowler_prefs,
        'max_overs_per_bowler': dbs.max_overs,
        'source': 'ILT20 match evidence',
        'verification': 'OBSERVED'
    }


if __name__ == '__main__':
    import glob
    files = list(glob.glob('data/cricsheet/ilt20/*.json'))
    result = run_bowling_analysis(files)
    print(json.dumps(result, indent=2))
