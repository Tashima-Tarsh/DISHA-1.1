"""Immutable local model cards with verified bytes, chronology and scope."""
from datetime import date
import hashlib
import json
import math
from pathlib import Path
import re

from .research_records import canonical


def _sha(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("A valid archive SHA-256 is required")
    return value


def _digest_file(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build_local_model_card(*, source_revision, cohort, format_name, gender,
                            model_path, evidence_path, archive_sha256,
                            feature_schema, chronology, metrics, validation_status):
    """Describe local artifacts; never infer deployment or scientific promotion."""
    if not isinstance(source_revision, str) or not re.fullmatch(r"[0-9a-f]{40}", source_revision):
        raise ValueError("Exact 40-character source revision required")
    if cohort != f"{gender}_{format_name}" or gender not in ("male", "female"):
        raise ValueError("Cohort must match gender and format")
    if format_name not in ("T20", "ODI", "T10", "TEST", "HUNDRED"):
        raise ValueError("Unsupported format")
    _sha(archive_sha256)
    model_path, evidence_path = Path(model_path), Path(evidence_path)
    if not model_path.is_file() or not evidence_path.is_file():
        raise FileNotFoundError("Local model and evidence artifacts required")
    if (not isinstance(feature_schema, dict) or not isinstance(feature_schema.get("version"), str)
            or not feature_schema["version"] or not isinstance(feature_schema.get("fields"), list)
            or not feature_schema["fields"] or any(not isinstance(field, str) or not field for field in feature_schema["fields"])):
        raise ValueError("A versioned nonempty feature schema is required")
    train_end = date.fromisoformat(chronology["train_end"])
    calibration_end = date.fromisoformat(chronology["calibration_end"])
    test_end = date.fromisoformat(chronology["test_end"])
    if not train_end < calibration_end <= test_end:
        raise ValueError("Invalid chronological train/calibration/test cutoffs")
    if not isinstance(metrics, dict) or not metrics:
        raise ValueError("Actual evaluation metrics required")
    for key, value in metrics.items():
        if not isinstance(key, str) or isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("Every metric must have a finite numeric value")
    if not isinstance(validation_status, str) or not validation_status.strip():
        raise ValueError("Explicit validation scope required")
    card = {
        "schema": "disha.model-card.v1", "source_revision": source_revision,
        "cohort": cohort, "format": format_name, "gender": gender,
        "model": {"path": model_path.name, "artifact_sha256": _digest_file(model_path)},
        "evidence": {"path": evidence_path.name, "artifact_sha256": _digest_file(evidence_path)},
        "archive_sha256": archive_sha256, "feature_schema": feature_schema,
        "chronology": dict(chronology), "metrics": dict(metrics),
        "validation_status": validation_status,
        "qualified_production_model": False,
    }
    card["card_id"] = hashlib.sha256(canonical(card)).hexdigest()[:32]
    return card


def load_model_card(card, *, base_directory):
    """Validate card identity, metadata and exact current local artifact bytes."""
    if not isinstance(card, dict) or card.get("schema") != "disha.model-card.v1":
        raise ValueError("Invalid model card schema")
    unsigned = {key: value for key, value in card.items() if key != "card_id"}
    if card.get("card_id") != hashlib.sha256(canonical(unsigned)).hexdigest()[:32]:
        raise ValueError("Model card identity mismatch")
    root = Path(base_directory)
    for kind in ("model", "evidence"):
        name = card[kind]["path"]
        if Path(name).name != name:
            raise ValueError("Model card paths must be local filenames")
        if _digest_file(root / name) != card[kind]["artifact_sha256"]:
            raise ValueError(f"{kind} artifact checksum mismatch")
    return card
