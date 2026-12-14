"""Player-specific conditional delivery model using canonical warehouse evidence."""
import numpy as np


class WarehouseConditionalModel:
    def __init__(self, evidence, global_probabilities, *, strength=80):
        self.evidence = evidence
        self.global_probabilities = np.asarray(global_probabilities, dtype=float)
        self.global_probabilities /= self.global_probabilities.sum()
        self.strength = strength
        self.match_format = "T20"

    def __call__(self, *, batter_id, bowler_id, phase, legal_balls, runs, wickets, target, free_hit, venue, innings, pitch_class="BALANCED"):
        stats = self.evidence.get(batter_id, {}).get("batting", {})
        if not stats or not stats.get("deliveries"):
            return self.global_probabilities.copy()
        n = stats["deliveries"]
        # Estimate only observed components; retain normalized global mass for
        # unsupported classes instead of fabricating player-specific rates.
        dots = stats["dots"]
        fours, sixes = stats["fours"], stats["sixes"]
        dismissals = stats["dismissals"]
        boundaries = fours + sixes
        observed = np.array([dots, max(0, n - dismissals - boundaries - dots), 0, 0, fours, sixes, dismissals, 0, 0], dtype=float)
        probabilities = (observed + self.strength * self.global_probabilities) / (n + self.strength)
        return probabilities / probabilities.sum()
