"""Explicit, development-only player fantasy-point mean/median shrinkage.

Raw joint samples and uncertainty intervals are not modified. The artifact must
contain only historical observations strictly before the fixture cutoff.
"""
import json
from pathlib import Path

import numpy as np

from scripts.evaluate_bbl_fantasy_shrinkage import estimate, weighted_quantile

VERSION = "disha.fantasy-shrinkage.artifact.v2"
STATUS = "DEVELOPMENT_ONLY_NOT_INDEPENDENT"
BBL_ARCHIVE_SHA256 = "f85f2b1031991151f0fe38ba879f46d2b63e1b0ce6929665c288752a90ae4732"
BBL_FOLD_REPORT_SHA256 = "98cd0ced2b239c7dc8e1024060771032eee77c1ce298b123a45749829c6b023e"
BBL_FOLD_TRAINING_IDS_SHA256 = "b19ba873ff9306e82b9fd6271b950573d8e8030a78f3efdc934299f05d0cdfc8"


def _population(population, *, require_population=False):
    from datetime import date
    if not isinstance(population, list) or (require_population and len(population) < 2):
        raise ValueError("Two or more population observations required")
    rows = []
    for row in population:
        if not isinstance(row, list) or len(row) not in (3, 4):
            raise ValueError("Population rows must contain points, weight and match date")
        value, weight = float(row[0]), float(row[1])
        if not np.isfinite(value) or not np.isfinite(weight) or weight <= 0:
            raise ValueError("Invalid population evidence")
        if not isinstance(row[2], str):
            raise ValueError("Observation match date required")
        observation_date = date.fromisoformat(row[2])
        match_id = row[3] if len(row) == 4 else None
        if match_id is not None and (not isinstance(match_id, str) or not match_id.isdigit()):
            raise ValueError("Observation match ID must be a Cricsheet identifier")
        rows.append((value, weight, observation_date, match_id))
    return rows


def _observations(players):
    return {pid: [(value, weight) for value, weight, _, _ in observations]
            for pid, observations in players.items()}


def load_shrinkage(path, *, expected_sha256):
    import hashlib
    import re
    if not isinstance(expected_sha256, str) or not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ValueError("Fantasy shrinkage expected SHA-256 is required")
    raw = Path(path).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Fantasy shrinkage digest mismatch")
    artifact = json.loads(raw)
    if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
        raise ValueError("Unsupported fantasy shrinkage artifact")
    if artifact.get("competition") != "BBL" or artifact.get("gender") != "male" or artifact.get("format") != "T20":
        raise ValueError("Fantasy shrinkage cohort must be male T20 BBL")
    for field in ("archive_sha256", "fold_report_sha256", "training_match_ids_sha256"):
        if not isinstance(artifact.get(field), str) or not re.fullmatch(r'[0-9a-f]{64}', artifact[field]):
            raise ValueError("Fantasy shrinkage provenance required: " + field)
    if artifact.get("archive_sha256") != BBL_ARCHIVE_SHA256:
        raise ValueError("Fantasy shrinkage BBL archive binding mismatch")
    if artifact.get("fold_report_sha256") != BBL_FOLD_REPORT_SHA256:
        raise ValueError("Fantasy shrinkage fold binding mismatch")
    if not isinstance(artifact.get("training_match_count"), int) or artifact["training_match_count"] < 1:
        raise ValueError("Fantasy shrinkage training match count required")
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
    cutoff = date.fromisoformat(artifact["cutoff"])
    match_ids = {match_id for observations in [*players.values(), population]
                 for _, _, _, match_id in observations}
    if len(match_ids) != artifact["training_match_count"]:
        raise ValueError("Fantasy shrinkage training match count mismatch")
    import hashlib as sha
    if sha.sha256(json.dumps(sorted(match_ids)).encode()).hexdigest() != artifact["training_match_ids_sha256"]:
        raise ValueError("Fantasy shrinkage training identities mismatch")
    fold_ids = artifact.get("fold_training_ids")
    used_ids = artifact.get("training_match_ids")
    if (not isinstance(fold_ids, list) or not all(isinstance(mid, str) and mid.isdigit() for mid in fold_ids)
            or fold_ids != sorted(set(fold_ids))):
        raise ValueError("Fantasy shrinkage fold training IDs invalid")
    if sha.sha256(json.dumps(fold_ids).encode()).hexdigest() != BBL_FOLD_TRAINING_IDS_SHA256:
        raise ValueError("Fantasy shrinkage fold training IDs binding mismatch")
    if (not isinstance(used_ids, list) or not all(isinstance(mid, str) and mid.isdigit() for mid in used_ids)
            or used_ids != sorted(set(used_ids))):
        raise ValueError("Fantasy shrinkage used training IDs invalid")
    if set(used_ids) != match_ids or len(used_ids) != artifact["training_match_count"]:
        raise ValueError("Fantasy shrinkage used training IDs mismatch")
    if not set(used_ids) <= set(fold_ids):
        raise ValueError("Fantasy shrinkage observations outside pinned fold")
    for observations in [*players.values(), population]:
        for _, _, observation_date, match_id in observations:
            if observation_date >= cutoff or match_id is None:
                raise ValueError("Fantasy shrinkage observations must be dated before cutoff with match identity")
    return {"players": _observations(players), "population": [(v, w) for v, w, _, _ in population],
            "cutoff": artifact["cutoff"],
            "competition": artifact["competition"], "gender": artifact["gender"], "format": artifact["format"],
            "archive_sha256": artifact["archive_sha256"],
            "fold_report_sha256": artifact["fold_report_sha256"],
            "training_match_ids_sha256": artifact["training_match_ids_sha256"],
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
