"""Explicit, development-only player fantasy-point mean/median shrinkage.

Raw joint samples and uncertainty intervals are not modified. The artifact must
contain only historical observations strictly before the fixture cutoff.
"""
import json
from pathlib import Path

import numpy as np

from scripts.evaluate_bbl_fantasy_shrinkage import estimate, weighted_quantile

VERSION = "disha.fantasy-shrinkage.artifact.v1"
STATUS = "DEVELOPMENT_ONLY_NOT_INDEPENDENT"


def _population(population, *, require_population=False):
    if not isinstance(population, list) or (require_population and len(population) < 2):
        raise ValueError("Two or more population observations required")
    rows = []
    for row in population:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("Population rows must contain points and weight")
        value, weight = float(row[0]), float(row[1])
        if not np.isfinite(value) or not np.isfinite(weight) or weight <= 0:
            raise ValueError("Invalid population evidence")
        rows.append((value, weight))
    return rows


def load_shrinkage(path, *, expected_sha256=None):
    import hashlib
    import re
    raw = Path(path).read_bytes()
    if expected_sha256 is not None and hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Fantasy shrinkage digest mismatch")
    artifact = json.loads(raw)
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported fantasy shrinkage artifact")
    if artifact.get("scoring_scope") != "ALL_BAT_RECONSTRUCTION_INDIRECT_RUN_OUT_APPROXIMATION":
        raise ValueError("Fantasy scoring scope must be explicit")
    if artifact.get("method") != "FIXED_50_PERCENT_SIMULATION_SHRINKAGE":
        raise ValueError("Unsupported shrinkage method")
    if artifact.get("blend") != .5 or artifact.get("population_pseudo_appearances") != 5 or artifact.get("half_life_days") != 730:
        raise ValueError("Unsupported shrinkage parameters")
    if not isinstance(artifact.get("cutoff"), str) or len(artifact["cutoff"]) != 10:
        raise ValueError("Shrinkage cutoff required")
    from datetime import date
    date.fromisoformat(artifact["cutoff"])
    if not isinstance(artifact.get("players"), dict):
        raise ValueError("Player evidence required")
    players = {}
    for pid, observations in artifact["players"].items():
        if not re.fullmatch(r'[0-9a-f]{8}', pid) or not isinstance(observations, list):
            raise ValueError("Invalid player evidence")
        players[pid] = _population(observations) if observations else []
    population = _population(artifact.get("population"), require_population=True)
    return {"players": players, "population": population, "cutoff": artifact["cutoff"],
            "scoring_scope": artifact["scoring_scope"], "version": VERSION, "status": STATUS,
            "method": artifact["method"], "blend": .5,
            "sha256": hashlib.sha256(raw).hexdigest()}


def apply_shrinkage(samples, player_ids, artifact):
    """Return separate estimates; do not alter joint uncertainty samples."""
    mean, median = estimate(np.asarray(samples, dtype=float), list(player_ids),
                            artifact["players"], artifact["population"])
    return {pid: {"mean": float(mean[index]), "median": float(median[index])}
            for index, pid in enumerate(player_ids)}


__all__ = ["VERSION", "STATUS", "load_shrinkage", "apply_shrinkage", "weighted_quantile"]
