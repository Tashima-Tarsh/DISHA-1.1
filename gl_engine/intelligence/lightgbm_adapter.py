"""Strict point-in-time adapter for a corrected LightGBM delivery candidate.

The adapter never reconstructs history from a match being simulated. Callers must
provide a frozen pre-match feature snapshot and only explicitly supported state
updates. It remains research-only until full-match and fantasy validation pass.
"""
import hashlib
import json
from dataclasses import dataclass
from typing import Mapping

import numpy as np

from .delivery import OUTCOMES
from .event_model import DISMISSALS


@dataclass(frozen=True)
class PredictionContext:
    features: Mapping[str, float]
    free_hit: bool = False


class LightGBMDeliveryAdapter:
    def __init__(self, artifact, booster=None):
        if artifact.get("schema_version") != 1 or artifact.get("status") != "RESEARCH_CANDIDATE_NOT_PROMOTED":
            raise ValueError("Unsupported candidate artifact")
        if artifact.get("model_type") != "lightgbm_text_booster":
            raise ValueError("Unsupported candidate model type")
        if len(artifact["classes"]) != len(OUTCOMES) or set(artifact["classes"]) != set(OUTCOMES):
            raise ValueError("Candidate event-class mapping mismatch")
        self._class_order = [artifact["classes"].index(name) for name in OUTCOMES]
        names = artifact["feature_names"]
        if len(names) != 43 or len(set(names)) != len(names) or any(not isinstance(name, str) or not name for name in names):
            raise ValueError("Invalid candidate feature schema")
        encoded = artifact["booster"].encode()
        if hashlib.sha256(encoded).hexdigest() != artifact["booster_sha256"]:
            raise ValueError("Candidate booster checksum mismatch")
        if booster is None:
            import lightgbm as lgb
            booster = lgb.Booster(model_str=artifact["booster"])
        if booster.num_feature() != len(names):
            raise ValueError("Booster feature count mismatch")
        if hasattr(booster, "feature_name") and tuple(booster.feature_name()) != tuple(names):
            raise ValueError("Booster feature schema mismatch")
        self.artifact = artifact
        self.feature_names = tuple(names)
        self.booster = booster
        self._index = {name: i for i, name in enumerate(names)}
        self.match_format = "T20"
        self.contextual = True

    def require_snapshot(self, snapshot):
        if not isinstance(snapshot, Mapping) or set(snapshot) != set(self.feature_names):
            missing = sorted(set(self.feature_names) - set(snapshot or {}))
            extra = sorted(set(snapshot or {}) - set(self.feature_names))
            raise ValueError(f"Candidate requires complete pre-match features; missing={missing}, extra={extra}")
        values = np.asarray([snapshot[name] for name in self.feature_names], dtype=float)
        if not np.isfinite(values).all():
            raise ValueError("Candidate features must be finite")
        return values

    def predict(self, snapshot, *, free_hit=False):
        values = self.require_snapshot(snapshot)
        raw = np.asarray(self.booster.predict(values.reshape(1, -1)), dtype=float)
        if raw.size != len(OUTCOMES) or not np.isfinite(raw).all():
            raise ValueError("Candidate returned invalid probabilities")
        probabilities = raw.reshape(-1)[self._class_order].copy()
        if (probabilities < 0).any() or probabilities.sum() <= 0:
            raise ValueError("Candidate returned invalid probability mass")
        probabilities /= probabilities.sum()
        probabilities.setflags(write=False)
        return probabilities

    def dismissal_probabilities(self, snapshot, *, free_hit=False):
        """Return admissible joint dismissal types for a delivery candidate.

        The nine-event model supplies wicket mass, not dismissal taxonomy. A
        caller supplies the empirical taxonomy separately; free hits retain only
        run-outs and remove all bowler-credited dismissal classes.
        """
        delivery = self.predict(snapshot, free_hit=False)
        wicket_mass = delivery[OUTCOMES.index("WICKET")]
        if wicket_mass <= 0:
            return {kind: 0.0 for kind in DISMISSALS}
        if free_hit:
            return {kind: wicket_mass if kind == "run out" else 0.0 for kind in DISMISSALS}
        return {kind: wicket_mass / len(DISMISSALS) for kind in DISMISSALS}

    def __call__(self, *, batter_id, bowler_id, phase, legal_balls, runs, wickets,
                 target, free_hit, venue, innings, pitch_class="BALANCED", **kwargs):
        snapshot = kwargs.pop("feature_snapshot", None)
        if snapshot is None:
            raise ValueError("A frozen pre-match feature snapshot is required")
        if kwargs:
            raise ValueError("Unsupported dynamic features: " + ", ".join(sorted(kwargs)))
        return self.predict(snapshot, free_hit=free_hit)

    def prime_innings(self, batters, bowlers, **kwargs):
        # Coverage is established by the snapshot builder, not hidden by fallback.
        return None

    @property
    def metadata(self):
        return {"status": self.artifact["status"], "dataset_sha256": self.artifact["dataset_sha256"],
                "feature_names": list(self.feature_names), "classes": OUTCOMES.copy(),
                "point_in_time_contract": "FROZEN_PRE_MATCH_SNAPSHOT_ONLY",
                "promotion": False}


def load_candidate(path):
    with open(path, "r", encoding="utf-8") as stream:
        artifact = json.load(stream)
    return LightGBMDeliveryAdapter(artifact)
