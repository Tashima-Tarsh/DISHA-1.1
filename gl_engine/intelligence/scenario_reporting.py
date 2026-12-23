"""Bounded scenario-frequency aggregation over simulated or observed ledgers."""
from collections import Counter
import hashlib
import json
import math

from .scenario_registry import REGISTRY


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class ScenarioAccumulator:
    """Count scenario labels without retaining full trajectory ledgers."""

    def __init__(self, registry=REGISTRY):
        self.registry = registry
        self.sample_count = 0
        self.innings_count = 0
        self.counts = Counter()
        self.digest = hashlib.sha256()

    def add(self, ledger, *, target=None, innings="first"):
        if not ledger:
            raise ValueError("A nonempty delivery ledger is required")
        labels = self.registry.match_labels(ledger, target=target, innings=innings)
        self.sample_count += 1
        self.innings_count += 1
        self.counts.update(labels)
        self.digest.update(_canonical({"innings": innings, "target": target, "labels": labels}))
        return labels

    def extend(self, other):
        """Merge a completed batch without sharing mutable counter state."""
        self.sample_count += other.sample_count
        self.innings_count += other.innings_count
        self.counts.update(other.counts)
        self.digest.update(_canonical(other.digest.hexdigest()))

    @classmethod
    def from_dict(cls, document):
        accumulator = cls()
        accumulator.sample_count = document["sample_count"]
        accumulator.innings_count = document["sample_count"]
        accumulator.counts.update({row["id"]: row["count"] for row in document["scenarios"]})
        accumulator.digest.update(bytes.fromhex(document["scenario_digest"]))
        return accumulator

    def to_dict(self):
        n = self.sample_count
        scenarios = []
        for definition in self.registry.scenarios:
            identifier = definition["id"]
            count = self.counts[identifier]
            frequency = count / n if n else None
            scenarios.append({"id": identifier, "count": count, "frequency": frequency,
                              "mcse": math.sqrt(frequency * (1 - frequency) / n) if n else None})
        return {
            "schema": "disha.scenario-intelligence.v1",
            "status": "AVAILABLE" if n else "UNAVAILABLE_NO_LEDGER",
            "sample_count": n,
            "scenarios": scenarios if n else [],
            "registry_version": self.registry.version,
            "registry_digest": self.registry.digest,
            "scenario_digest": self.digest.hexdigest(),
            "probability_scope": "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES",
            "calibrated": False,
        }


def summarize_scenarios(ledgers, *, target=None, innings="first"):
    ledgers = list(ledgers)
    accumulator = ScenarioAccumulator()
    if not ledgers:
        return accumulator.to_dict()
    for ledger in ledgers:
        accumulator.add(ledger, target=target, innings=innings)
    return accumulator.to_dict()
