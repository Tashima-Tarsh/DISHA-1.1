"""Competition and phase specific empirical Bayes delivery model."""
import numpy as np
from .delivery import OUTCOMES, WICKET


class WarehouseConditionalModel:
    def __init__(self, evidence, global_probabilities, *, strength=80, match_format="T20"):
        self.evidence = evidence
        p = np.array(global_probabilities, dtype=float, copy=True)
        if (p.shape != (len(OUTCOMES),) or not np.isfinite(p).all() or
                min(p) < 0 or p.sum() <= 0 or strength <= 0 or not np.isfinite(strength)):
            raise ValueError("Invalid prior or shrinkage")
        self.global_probabilities = p / p.sum()
        self.strength = strength
        self.match_format = match_format
        self.cache = {}

    def __call__(self, *, batter_id, bowler_id, phase, free_hit=False, **context):
        key = batter_id, bowler_id, phase, free_hit
        if key not in self.cache:
            p = self.global_probabilities
            posteriors = []
            for pid, role in ((batter_id, "batting"), (bowler_id, "bowling")):
                stats = self.evidence.get(pid, {}).get(role, {})
                events = stats.get("events", {}).get(phase)
                if events is None:
                    continue  # Legacy overlapping counts cannot identify event frequencies.
                x = np.asarray(events, float)
                if x.shape != p.shape or not np.isfinite(x).all() or min(x) < 0:
                    raise ValueError("Invalid event counts")
                posteriors.append((x + self.strength * p) / (x.sum() + self.strength))
            q = np.mean(posteriors, axis=0) if posteriors else p.copy()
            if free_hit:
                q[WICKET] = 0
                if q.sum() <= 0:
                    raise ValueError("No free hit mass")
                q /= q.sum()
            self.cache[key] = q
        return self.cache[key].copy()
