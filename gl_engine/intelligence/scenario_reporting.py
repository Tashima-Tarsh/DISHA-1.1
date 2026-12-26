"""Bounded scenario-frequency aggregation over simulated or observed ledgers."""
from collections import Counter
import hashlib
import json
import math

from .scenario_registry import REGISTRY, REGISTRY_50


def _canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


class ScenarioAccumulator:
    """Count scenario labels without retaining full trajectory ledgers."""

    def __init__(self, registry=REGISTRY_50):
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
        if self.registry.digest != other.registry.digest:
            raise ValueError("Cannot merge different scenario registries")
        self.sample_count += other.sample_count
        self.innings_count += other.innings_count
        self.counts.update(other.counts)
        self.digest.update(_canonical(other.digest.hexdigest()))

    @classmethod
    def from_dict(cls, document):
        registry = REGISTRY if document.get("registry_digest") == REGISTRY.digest else REGISTRY_50
        if document.get("registry_digest") != registry.digest:
            raise ValueError("Unknown scenario registry")
        accumulator = cls(registry)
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
    event_counts = Counter(label["scenario_id"] for label in labels)
    counts = Counter({identifier: sum(identifier in match["scenario_ids"] for match in matches)
                      for identifier in event_counts})
    opportunities = {}
    for match in matches:
        participants = {}
        for label in match["labels"]:
            for pid in label.get("beneficiary_player_ids", []):
                row = participants.setdefault(pid, {"events": 0, "ids": set()})
                row["events"] += 1
                row["ids"].add(label["scenario_id"])
        for pid, observed in participants.items():
            row = opportunities.setdefault(pid, {"scenario_count": 0, "match_count": 0,
                                                 "beneficiary_scenario_ids": set()})
            row["scenario_count"] += observed["events"]
            row["match_count"] += 1
            row["beneficiary_scenario_ids"].update(observed["ids"])
    opportunities = {pid: {"scenario_count": row["scenario_count"], "match_count": row["match_count"],
                           "beneficiary_scenario_ids": sorted(row["beneficiary_scenario_ids"])}
                     for pid, row in opportunities.items()}
    return {
        "schema": "disha.scenario-match-summary.v1",
        "status": "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES",
        "sample_count": n,
        "scenarios": [{"id": row["id"], "count": counts[row["id"]], "match_count": counts[row["id"]],
                       "event_count": event_counts[row["id"]],
                       "frequency": counts[row["id"]] / n,
                       "mcse": math.sqrt(max(0.0, (counts[row["id"]] / n) * (1 - counts[row["id"]] / n)) / n)}
                      for row in registry["scenarios"]],
        "player_opportunities": opportunities,
        "unavailable_scenarios": sorted({row["scenario_id"] for match in matches for row in match.get("unavailable_scenarios", [])}),
        "calibrated": False,
        "limitations": ["Scenario frequencies from simulated ledgers, not learned pre-match probabilities",
                        "Opportunity counts indicate event participation, not guaranteed fantasy benefit"],
    }


def combine_match_summaries(summaries):
    """Combine bounded match summaries without confusing innings with matches."""
    documents = list(summaries)
    if not documents:
        raise ValueError("At least one match summary required")
    registry = {"count": 50, "scenarios": documents[0].get("scenarios", [])}
    if (len(registry["scenarios"]) != 50 or any(document.get("calibrated") is not False
            or [row["id"] for row in document.get("scenarios", [])] != [row["id"] for row in registry["scenarios"]]
            for document in documents)):
        raise ValueError("Consistent 50-scenario batch summaries required")
    for document in documents:
        count = document.get("sample_count")
        if type(count) is not int or count < 1:
            raise ValueError("Positive batch match count required")
        # Legacy aggregate summaries lack explicit match/event counts and cannot
        # be safely combined when an event occurs in both innings.
        for row in document["scenarios"]:
            if "match_count" not in row or "event_count" not in row:
                raise ValueError("Legacy aggregate summaries require match/event counts")
            affected, events = row["match_count"], row["event_count"]
            if (type(affected) is not int or type(events) is not int
                    or not 0 <= affected <= count or not affected <= events):
                raise ValueError("Scenario match and event counts must be nonnegative and aligned")
    total = sum(document["sample_count"] for document in documents)
    result = {"schema": "disha.scenario-match-summary.v1",
              "status": "DESCRIPTIVE_SCENARIO_FREQUENCIES_NOT_CALIBRATED_PROBABILITIES",
              "sample_count": total, "calibrated": False,
              "scenarios": [], "player_opportunities": {},
              "unavailable_scenarios": sorted({sid for document in documents
                                               for sid in document.get("unavailable_scenarios", [])}),
              "limitations": ["Scenario frequencies from simulated ledgers, not learned pre-match probabilities",
                              "Opportunity counts indicate event participation, not guaranteed fantasy benefit"]}
    for index, definition in enumerate(registry["scenarios"]):
        affected = sum(document["scenarios"][index]["match_count"] for document in documents)
        events = sum(document["scenarios"][index]["event_count"] for document in documents)
        frequency = affected / total
        result["scenarios"].append({"id": definition["id"], "count": affected,
            "match_count": affected, "event_count": events, "frequency": frequency,
            "mcse": math.sqrt(frequency * (1 - frequency) / total)})
    for document in documents:
        for pid, observed in document.get("player_opportunities", {}).items():
            row = result["player_opportunities"].setdefault(pid, {"scenario_count": 0, "match_count": 0,
                                                                  "beneficiary_scenario_ids": set()})
            row["scenario_count"] += observed.get("scenario_count", 0)
            row["match_count"] += observed.get("match_count", document["sample_count"])
            row["beneficiary_scenario_ids"].update(observed.get("beneficiary_scenario_ids", []))
    result["player_opportunities"] = {pid: {**row, "beneficiary_scenario_ids": sorted(row["beneficiary_scenario_ids"])}
                                     for pid, row in result["player_opportunities"].items()}
    return result


def summarize_scenarios(ledgers, *, target=None, innings="first"):
    ledgers = list(ledgers)
    accumulator = ScenarioAccumulator()
    if not ledgers:
        return accumulator.to_dict()
    for ledger in ledgers:
        accumulator.add(ledger, target=target, innings=innings)
    return accumulator.to_dict()
