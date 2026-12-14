"""Historical compound-delivery evidence for cricket event modeling.

This module extracts observed Cricsheet events; it does not invent probabilities.
The fitted distributions are empirical/shrunk and remain separate from the
nine-event delivery model until independently validated.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass

from .delivery import _documents, _eligible

DISMISSALS = ("bowled", "caught", "caught and bowled", "lbw", "run out", "stumped", "hit wicket")
EXTRA_TYPES = ("wides", "noballs", "byes", "legbyes", "penalty")


def extract_event(row, registry):
    """Return a complete observed event, preserving compound runs and wickets."""
    runs = row.get("runs", {})
    batter_runs = runs.get("batter", 0)
    extras = runs.get("extras", 0)
    total = runs.get("total", 0)
    if any(type(x) is not int or x < 0 for x in (batter_runs, extras, total)) or batter_runs + extras != total:
        raise ValueError("Invalid delivery runs")
    extra = row.get("extras", {})
    if any(kind not in EXTRA_TYPES for kind in extra):
        raise ValueError("Unsupported extra type")
    if any(type(value) is not int or value < 0 for value in extra.values()):
        raise ValueError("Invalid extra count")
    dismissals = []
    for wicket in row.get("wickets", []):
        kind = wicket.get("kind")
        if kind not in DISMISSALS:
            # Retirements/obstructing the field require a separate explicit model.
            return {"supported": False, "reason": kind}
        player_out = registry.get(wicket.get("player_out"))
        if not player_out:
            raise ValueError("Missing dismissed-player identity")
        fielders = []
        for fielder in wicket.get("fielders", []):
            name = registry.get(fielder.get("name"))
            if not name:
                return {"supported": False, "reason": "unmapped_fielder_identity"}
            fielders.append({"id": name, "role": fielder.get("role")})
        dismissals.append({"kind": kind, "player_out": player_out, "fielders": fielders})
    return {"supported": True, "batter_runs": batter_runs, "extras": extras, "total": total,
            "extra_types": dict(extra), "dismissals": dismissals,
            "non_boundary": bool(runs.get("non_boundary", False)),
            "legal": not (extra.get("wides") or extra.get("noballs")),
            "free_hit_next": "noballs" in extra}


@dataclass
class EventPrior:
    """Smoothed empirical dismissal distribution, not a calibrated player model."""
    observations: Counter
    strength: float = 40.0

    @classmethod
    def fit(cls, source, *, gender="male", before=None, strength=40.0):
        counts = Counter()
        for _, raw in _documents(source):
            doc = __import__("json").loads(raw)
            info = doc.get("info", {})
            if not _eligible(info, gender, "T20"):
                continue
            if before and max(info.get("dates", [""])) >= before:
                continue
            registry = info.get("registry", {}).get("people", {})
            for innings in doc.get("innings", []):
                for over in innings.get("overs", []):
                    for row in over.get("deliveries", []):
                        event = extract_event(row, registry)
                        if not event["supported"]:
                            continue
                        for dismissal in event["dismissals"]:
                            counts[dismissal["kind"]] += 1
        return cls(counts, strength)

    def probabilities(self):
        total = sum(self.observations.values())
        if not total:
            raise ValueError("No observed dismissal evidence")
        prior = self.strength / len(DISMISSALS)
        return {kind: (self.observations[kind] + prior) / (total + self.strength) for kind in DISMISSALS}

    def as_dict(self):
        return {"status": "EMPIRICAL_RESEARCH_ONLY", "dismissal_counts": dict(self.observations),
                "dismissal_classes": DISMISSALS, "probabilities": self.probabilities(),
                "fielding_probability_model": "NOT_CALIBRATED", "scope": "Observed conditional-support events only"}


class ShrunkDismissalModel(EventPrior):
    """Phase/venue-shrunk empirical dismissal-type model.

    It is conditional on a sampled dismissal and does not provide fielder or
    direct-run-out probabilities. Those remain explicit uncertainty inputs.
    """
    def __init__(self, global_counts, group_counts, strength=40.0):
        super().__init__(global_counts, strength)
        self.group_counts = group_counts
        self.strength = strength
        self.global_probabilities = self.probabilities()

    def conditional_probabilities(self, phase, venue=None):
        counts = self.group_counts.get((phase, venue), Counter())
        n = sum(counts.values())
        return {kind: (counts[kind] + self.strength * self.global_probabilities[kind]) /
                (n + self.strength) for kind in DISMISSALS}
