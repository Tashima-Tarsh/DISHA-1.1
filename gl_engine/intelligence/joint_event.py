"""Coherent compound delivery targets without nine-class information loss."""
from dataclasses import dataclass
from collections import Counter
import hashlib
import json

from .event_model import extract_event, EXTRA_TYPES


BATTER_CLASSES = {0: "dot_ball", 1: "one_run", 2: "two_runs", 3: "three_runs", 4: "four_runs", 6: "six_runs"}
BOWLER_CREDIT = {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}


@dataclass(frozen=True)
class JointEvent:
    batter_runs: int
    extras_by_type: dict
    total_runs: int
    dismissals: tuple
    legal: bool
    free_hit_next: bool
    non_boundary: bool
    outcome_vector: dict
    bowler_credited_dismissal: bool
    event_id: str = ""

    @classmethod
    def from_cricsheet(cls, row, registry):
        event = extract_event(row, registry)
        if not event["supported"]:
            raise ValueError("Unsupported dismissal: " + event["reason"])
        raw_batter = row.get("batter")
        for dismissal in event["dismissals"]:
            if dismissal["kind"] in BOWLER_CREDIT and dismissal["player_out"] != registry.get(raw_batter):
                raise ValueError("Bowler-credited dismissal requires striker player_out")
        extras = dict(event["extra_types"])
        if sum(extras.values()) != event["extras"]:
            raise ValueError("Inconsistent delivery runs and extras")
        if event["batter_runs"] not in BATTER_CLASSES:
            raise ValueError("Unsupported batter-runs target; preserve as an explicit new event class")
        vector = {name: 0 for name in [*BATTER_CLASSES.values(), "dismissal", "wide", "no_ball", "other_extras"]}
        vector[BATTER_CLASSES[event["batter_runs"]]] = 1
        vector["dismissal"] = int(bool(event["dismissals"]))
        vector["wide"] = int(extras.get("wides", 0) > 0)
        vector["no_ball"] = int(extras.get("noballs", 0) > 0)
        vector["other_extras"] = int(any(extras.get(name, 0) > 0 for name in ("byes", "legbyes", "penalty")))
        credited = any(row["kind"] in BOWLER_CREDIT for row in event["dismissals"])
        payload = {
            "batter_runs": event["batter_runs"], "extras_by_type": extras,
            "total_runs": event["total"], "dismissals": event["dismissals"],
            "legal": event["legal"], "free_hit_next": event["free_hit_next"],
            "non_boundary": event["non_boundary"], "outcome_vector": vector,
            "bowler_credited_dismissal": credited,
        }
        identifier = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        return cls(**payload, event_id=identifier)


def empirical_outcome_distribution(events):
    """Compute marginal and exact joint frequencies over observed deliveries."""
    events = list(events)
    if not events:
        raise ValueError("At least one observed joint event required")
    n = len(events)
    names = [*BATTER_CLASSES.values(), "dismissal", "wide", "no_ball", "other_extras"]
    marginals = {name: sum(event.outcome_vector[name] for event in events) / n for name in names}
    joint = Counter(json.dumps({
        "batter_runs": event.batter_runs, "extras_by_type": event.extras_by_type,
        "dismissals": event.dismissals, "legal": event.legal,
        "free_hit_next": event.free_hit_next, "non_boundary": event.non_boundary,
    }, sort_keys=True, separators=(",", ":")) for event in events)
    return {
        "schema": "disha.joint-event-empirical-distribution.v1",
        "observations": n,
        "marginal_probabilities": marginals,
        "joint_event_probabilities": {key: count / n for key, count in sorted(joint.items())},
        "compound_delivery_frequency": sum(
            int((int(bool(event.dismissals)) + int(bool(event.extras_by_type)) + int(event.batter_runs > 0)) > 1)
            for event in events) / n,
        "smoothing": "NONE_EMPIRICAL_FREQUENCIES_ONLY",
    }
