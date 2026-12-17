"""Explicit, provenance-bound experimental delivery phase adjustment."""
import hashlib
import json
from pathlib import Path
from datetime import date
import numpy as np
from .delivery import OUTCOMES, PHASES, WICKET

DIAGNOSTIC_SHA256 = "75f7cfaf7def528e503ecb97a1a39faacf682ffbb1243c5896b3396a8dba066b"
COMPETITIONS = {"T20": "ILT20", "ODI": "ODI"}

class PhaseAdjustedDelivery:
    """Retrospective development correction, never a promoted model."""
    def __init__(self, model, *, artifact, model_path, gender, competition, fixture_date):
        raw = Path(artifact).read_bytes()
        if hashlib.sha256(raw).hexdigest() != DIAGNOSTIC_SHA256:
            raise ValueError("Unverified phase diagnostic")
        if gender != "male" or competition != COMPETITIONS.get(model.match_format):
            raise ValueError("Phase diagnostic does not cover requested competition/gender")
        record = json.loads(raw)[model.match_format]
        if record["status"] != "RETROSPECTIVE_DEVELOPMENT_DIAGNOSTIC_NOT_INDEPENDENT":
            raise ValueError("Unexpected phase diagnostic scope")
        if hashlib.sha256(Path(model_path).read_bytes()).hexdigest() != record["model_sha256"]:
            raise ValueError("Phase adjustment model hash mismatch")
        if fixture_date <= date.fromisoformat(record["model_as_of"]):
            raise ValueError("Phase diagnostic cutoff must precede fixture")
        if set(record["phase"]) != set(PHASES):
            raise ValueError("Incomplete phase diagnostic")
        self.ratios = {}
        for phase in PHASES:
            p = record["phase"][phase]
            ratio = np.asarray(p["ratio"], dtype=float)
            if ratio.shape != (len(OUTCOMES),) or not np.isfinite(ratio).all() or np.any(ratio <= 0):
                raise ValueError("Invalid phase correction")
            if p["corrected_test_log_loss"] >= p["baseline_test_log_loss"]:
                raise ValueError("Phase correction did not improve development diagnostic")
            self.ratios[phase] = ratio
        self.model = model
        self.index = model.index
        self.artifact = model.artifact
        self.match_format = model.match_format
        self.competition = competition
        self.record = record
        self.cache = {}

    def require_coverage(self, batters, bowlers):
        return self.model.require_coverage(batters, bowlers)

    def __call__(self, *, batter_id, bowler_id, phase, free_hit=False, **context):
        key = (batter_id, bowler_id, phase, bool(free_hit), context.get("venue"), context.get("innings"))
        if key not in self.cache:
            p = np.asarray(self.model(batter_id=batter_id, bowler_id=bowler_id, phase=phase,
                                      free_hit=free_hit, **context), dtype=float)*self.ratios[phase]
            if free_hit:
                p[WICKET] = 0
            if not np.isfinite(p).all() or np.any(p<0) or p.sum()<=0:
                raise ValueError("Invalid adjusted probabilities")
            p /= p.sum()
            p.setflags(write=False)
            if len(self.cache) >= 8192:
                self.cache.clear()
            self.cache[key] = p
        return self.cache[key]

    def metadata(self):
        return {"status": self.record["status"], "competition": self.competition,
                "artifact_sha256": DIAGNOSTIC_SHA256, "model_sha256": self.record["model_sha256"],
                "predictive_validation": False, "promotion": False}
