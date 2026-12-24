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


def summarize_matches(evaluated_matches, *, registry):
    """Aggregate descriptive 50-scenario labels with uncertainty and opportunities."""
    matches = list(evaluated_matches)
    if not matches or not isinstance(registry, dict) or registry.get("count") != 50:
        raise ValueError("At least one evaluated 50-scenario match required")
    n = len(matches)
    labels = [label for match in matches for label in match["labels"]]
    counts = Counter(label["scenario_id"] for label in labels)
    opportunities = {}
    for label in labels:
        for pid in label.get("beneficiary_player_ids", []):
            row = opportunities.setdefault(pid, {"scenario_count": 0, "beneficiary_scenario_ids": set()})
            row["scenario_count"] += 1
            row["beneficiary_scenario_ids"].add(label["scenario_id"])
    opportunities = {pid: {"scenario_count": row["scenario_count"],
                           "beneficiary_scenario_ids": sorted(row["beneficiary_scenario_ids"])}
                     for pid, row in opportunities.items()}
    return {
        "schema": "disha.scenario-match-summary.v1",
        "status": "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES",
        "sample_count": n,
        "scenarios": [{"id": row["id"], "count": counts[row["id"]],
                       "frequency": counts[row["id"]] / n,
                       "mcse": math.sqrt(max(0.0, (counts[row["id"]] / n) * (1 - counts[row["id"]] / n)) / n)}
                      for row in registry["scenarios"]],
        "player_opportunities": opportunities,
        "unavailable_scenarios": sorted({row["scenario_id"] for match in matches for row in match.get("unavailable_scenarios", [])}),
        "calibrated": False,
        "limitations": ["Scenario frequencies from simulated ledgers, not learned pre-match probabilities",
                        "Opportunity counts indicate event participation, not guaranteed fantasy benefit"],
    }


def summarize_scenarios(ledgers, *, target=None, innings="first"):
    ledgers = list(ledgers)
    accumulator = ScenarioAccumulator()
    if not ledgers:
        return accumulator.to_dict()
    for ledger in ledgers:
        accumulator.add(ledger, target=target, innings=innings)
    return accumulator.to_dict()
