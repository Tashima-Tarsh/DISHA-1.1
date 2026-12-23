"""Chronologically fitted conditional distributions over complete delivery events."""
from collections import Counter, defaultdict
from dataclasses import asdict
from datetime import date
import hashlib
import json
import math
import re

from .delivery import format_phase
from .delivery_state import DeliveryState
from .joint_event import JointEvent
from .player_representation import fit_player_registry, normalize_format, observations_from_matches
from .research_records import canonical


def _phase(fmt, over):
    if fmt == "HUNDRED":
        return "POWERPLAY" if over < 4 else "DEATH" if over >= 16 else "MIDDLE"
    if fmt == "TEST":
        return "POWERPLAY" if over < 80 else "MIDDLE"
    return format_phase(over, fmt)


def _empty_state(info, match_id, day, history):
    return {
        "format": normalize_format(info["match_type"]), "competition": info.get("competition", "unknown"),
        "venue": info.get("venue", "unknown"), "observed_at": day + "T00:00:00Z",
        "pre_match_history": history,
    }


def extract_training_rows(matches, *, format_name, styles=None, weather=None, pitch_evidence=None):
    """Extract one state/target pair per raw delivery, without same-day history leakage."""
    fmt = normalize_format(format_name)
    ordered = []
    for match in matches:
        info = match.get("info", {})
        if normalize_format(info.get("match_type", "")) != fmt:
            continue
        if not info.get("dates"):
            raise ValueError("Match dates required")
        day = max(date.fromisoformat(value) for value in info["dates"]).isoformat()
        match_id = match.get("match_id") or info.get("match_id")
        if not match_id:
            raise ValueError("Match ID required")
        ordered.append((day, match_id, match))
    ordered.sort(key=lambda row: (row[0], row[1]))
    rows = []
    prior_matches = []
    index = 0
    while index < len(ordered):
        day = ordered[index][0]
        end = index
        while end < len(ordered) and ordered[end][0] == day:
            end += 1
        history = fit_player_registry(
            observations_from_matches(prior_matches, format_name=fmt), format_name=fmt,
            as_of=day, archive_sha256="0" * 64, styles=styles,
        ) if prior_matches else fit_player_registry([], format_name=fmt, as_of=day, archive_sha256="0" * 64, styles=styles)
        for _, match_id, match in ordered[index:end]:
            info = match["info"]
            registry = info.get("registry", {}).get("people", {})
            if not registry:
                raise ValueError("Canonical people registry required")
            target = None
            if len(match.get("innings", [])) >= 2:
                first_runs = sum(delivery["runs"]["total"] for over in match["innings"][0]["overs"] for delivery in over["deliveries"])
                target = first_runs + 1
            for inning_number, innings in enumerate(match.get("innings", []), 1):
                if innings.get("super_over"):
                    continue
                base = _empty_state(info, match_id, day, history)
                base.update({"innings": inning_number, "runs": 0, "wickets": 0})
                legal = 0
                balls_faced = Counter()
                bowler_balls = Counter()
                partnership = 0
                free_hit = False
                for over in innings.get("overs", []):
                    over_number = over["over"]
                    if over_number != legal // (5 if fmt == "HUNDRED" else 6):
                        raise ValueError("Illegal over progression for legal deliveries")
                    physical = 0
                    for raw in over.get("deliveries", []):
                        physical += 1
                        people = (raw.get("batter"), raw.get("non_striker"), raw.get("bowler"))
                        if any(name not in registry for name in people):
                            raise ValueError("Delivery participant missing from canonical registry")
                        striker, non_striker, bowler = (registry[name] for name in people)
                        event = JointEvent.from_cricsheet(raw, registry)
                        total_balls = (20 if fmt in ("T20", "HUNDRED") else 50 if fmt == "ODI" else 10 if fmt == "T10" else 90) * (5 if fmt == "HUNDRED" else 6)
                        remaining = max(0, total_balls - legal)
                        required = None
                        if inning_number == 2 and target is not None and remaining:
                            required = max(0.0, (target - base["runs"]) / remaining * (5 if fmt == "HUNDRED" else 6))
                        striker_style = (styles or {}).get(striker, {})
                        bowler_style = (styles or {}).get(bowler, {})
                        state = DeliveryState(
                            **base, over=over_number, ball=legal % (5 if fmt == "HUNDRED" else 6) + 1,
                            striker=striker, non_striker=non_striker, bowler=bowler,
                            batting_hand=striker_style.get("batting_hand"), bowling_style=bowler_style.get("bowling_style"),
                            balls_remaining=remaining, required_run_rate=required,
                            batter_balls_faced=balls_faced[striker], bowler_workload=bowler_balls[bowler],
                            partnership_runs=partnership, match_phase=_phase(fmt, over_number),
                            weather=(weather or {}).get(match_id), pitch_evidence=(pitch_evidence or {}).get(match_id),
                        )
                        target_record = asdict(event)
                        rows.append({"match_id": match_id, "match_date": day, "state": state.to_dict(), "target": target_record})
                        base["runs"] += event.total_runs
                        base["wickets"] += len(event.dismissals)
                        legal += int(event.legal)
                        balls_faced[striker] += int(not raw.get("extras", {}).get("wides"))
                        bowler_balls[bowler] += int(event.legal)
                        partnership = 0 if event.dismissals else partnership + event.total_runs
                        free_hit = event.free_hit_next
            prior_matches.append(match)
        index = end
    return rows


def joint_brier(actual, prediction):
    """Brier sum over the nonexclusive marginal outcome vector."""
    margins = prediction["marginal_probabilities"]
    return float(sum((actual["outcome_vector"][name] - margins.get(name, 0.0)) ** 2 for name in actual["outcome_vector"]))


def _keys(state):
    chase = state.get("required_run_rate")
    pressure = "NA" if chase is None else "HIGH" if chase >= 10 else "MEDIUM" if chase >= 7 else "LOW"
    base = (state["format"], state["innings"], state["match_phase"], min(3, state["wickets"] // 3), pressure)
    return [base, (state["venue"], *base), (state["striker"], state["bowler"], *base)]


class JointDeliveryModel:
    """Shrunk conditional empirical joint-event model with exact replay vocabulary."""

    def __init__(self, artifact):
        self.artifact = artifact

    @classmethod
    def fit(cls, rows, *, format_name, as_of, archive_sha256):
        if not re.fullmatch(r"[0-9a-f]{64}", archive_sha256):
            raise ValueError("Source archive SHA-256 required")
        cutoff = date.fromisoformat(as_of)
        rows = [row for row in rows if date.fromisoformat(row["match_date"]) < cutoff]
        if not rows:
            raise ValueError("No historical deliveries before training cutoff")
        if any(date.fromisoformat(row["match_date"]) >= cutoff for row in rows):
            raise ValueError("Training cutoff excludes same-day/future observations")
        events = {}
        for row in rows:
            events[row["target"]["event_id"]] = row["target"]
        global_counts = Counter(row["target"]["event_id"] for row in rows)
        groups = [defaultdict(Counter) for _ in range(3)]
        for row in rows:
            for level, key in enumerate(_keys(row["state"])):
                groups[level][key][row["target"]["event_id"]] += 1
        artifact = {
            "schema": "disha.joint-delivery-model.v1", "format": normalize_format(format_name),
            "as_of": as_of, "archive_sha256": archive_sha256,
            "training_deliveries": len(rows), "training_matches": len({row["match_id"] for row in rows}),
            "events": events, "global_counts": dict(global_counts),
            "groups": [[{"key": list(key), "counts": dict(counts)} for key, counts in sorted(group.items(), key=lambda item: repr(item[0]))] for group in groups],
            "strength": [2.0, 12.0, 48.0],
            "features": ["format", "innings", "match_phase", "wickets_bucket", "required_rate_band", "venue", "striker", "bowler"],
        }
        artifact["artifact_id"] = hashlib.sha256(canonical(artifact)).hexdigest()
        return cls(artifact)

    @classmethod
    def from_dict(cls, artifact):
        if artifact.get("schema") != "disha.joint-delivery-model.v1":
            raise ValueError("Unsupported joint delivery artifact")
        identity = {key: value for key, value in artifact.items() if key != "artifact_id"}
        if artifact.get("artifact_id") != hashlib.sha256(canonical(identity).encode()).hexdigest():
            raise ValueError("Joint delivery artifact checksum mismatch")
        return cls(artifact)

    def to_dict(self):
        return self.artifact

    def _distribution(self, counts):
        events = self.artifact["events"]
        k = len(events)
        total = sum(counts.values())
        # Reserve explicit probability for a genuinely unseen compound outcome.
        probabilities = {event: (counts.get(event, 0) + 0.5) / (total + 0.5 * (k + 1)) for event in events}
        return probabilities, 0.5 / (total + 0.5 * (k + 1))

    def predict(self, state):
        probabilities, unseen = self._distribution(self.artifact["global_counts"])
        chosen = 0
        for level, key in enumerate(_keys(state)):
            record = next((item for item in self.artifact["groups"][level] if tuple(item["key"]) == key), None)
            if record is None:
                continue
            local, local_unseen = self._distribution(record["counts"])
            total = sum(record["counts"].values())
            strength = self.artifact["strength"][level]
            weight = total / (total + strength)
            probabilities = {event: weight * local[event] + (1 - weight) * probabilities[event] for event in probabilities}
            unseen = weight * local_unseen + (1 - weight) * unseen
            chosen = level + 1
        events = dict(self.artifact["events"])
        if unseen:
            events["UNSEEN_COMPOUND"] = None
            probabilities["UNSEEN_COMPOUND"] = unseen
        margins = Counter()
        for event, probability in probabilities.items():
            record = events[event]
            if record is not None:
                for name, value in record["outcome_vector"].items():
                    margins[name] += probability * value
        return {
            "status": "TRAINED_JOINT_DISTRIBUTION", "conditioning_level": chosen,
            "probabilities": probabilities, "events": events,
            "marginal_probabilities": dict(margins), "unseen_probability": unseen,
            "artifact_id": self.artifact["artifact_id"],
        }

    def log_loss(self, actual, prediction):
        probability = prediction["probabilities"].get(actual["event_id"], prediction["unseen_probability"])
        return -math.log(max(probability, 1e-15))

    def evaluate(self, rows):
        rows = list(rows)
        if not rows:
            raise ValueError("Held-out deliveries required")
        baseline, baseline_unseen = self._distribution(self.artifact["global_counts"])
        losses, baseline_losses, briers, baseline_briers = [], [], [], []
        for row in rows:
            actual = row["target"]
            prediction = self.predict(row["state"])
            losses.append(self.log_loss(actual, prediction))
            baseline_losses.append(-math.log(max(baseline.get(actual["event_id"], baseline_unseen), 1e-15)))
            briers.append(joint_brier(actual, prediction))
            margins = Counter()
            for event, probability in baseline.items():
                for name, value in self.artifact["events"][event]["outcome_vector"].items():
                    margins[name] += probability * value
            baseline_briers.append(sum((actual["outcome_vector"][name] - margins[name]) ** 2 for name in actual["outcome_vector"]))
        return {
            "observations": len(rows), "matches": len({row["match_id"] for row in rows}),
            "log_loss": sum(losses) / len(rows), "baseline_log_loss": sum(baseline_losses) / len(rows),
            "brier": sum(briers) / len(rows), "baseline_brier": sum(baseline_briers) / len(rows),
            "scope": "EXACT_COMPOUND_OUTCOME_AND_NONEXCLUSIVE_MARGINS",
        }
