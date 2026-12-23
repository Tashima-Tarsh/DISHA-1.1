from datetime import datetime, timezone
import hashlib
import json

import pytest

from gl_engine.intelligence.model_cards import build_local_model_card, load_model_card


def write_json(path, value):
    path.write_text(json.dumps(value))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_card_binds_real_file_hashes_chronology_and_metrics(tmp_path):
    model = tmp_path / "model.json"
    evidence = tmp_path / "evidence.json"
    model_sha = write_json(model, {"features": ["phase=POWERPLAY"], "train_end": "2024-01-01"})
    evidence_sha = write_json(evidence, {"players": {}})
    card = build_local_model_card(
        source_revision="93b763bb4ee1d189b065e3ce6e192b1daa408e42",
        cohort="male_T20", format_name="T20", gender="male",
        model_path=model, evidence_path=evidence,
        archive_sha256="a" * 64,
        feature_schema={"version": "delivery-v1", "fields": ["phase=POWERPLAY"]},
        chronology={"train_end": "2024-01-01", "calibration_end": "2025-01-01", "test_end": "2026-01-01"},
        metrics={"test_log_loss": 1.2, "baseline_log_loss": 1.3},
        validation_status="HISTORICAL_RESEARCH_NOT_FULL_FANTASY_CERTIFIED",
    )
    assert card["model"]["artifact_sha256"] == model_sha
    assert card["evidence"]["artifact_sha256"] == evidence_sha
    assert card["validation_status"] == "HISTORICAL_RESEARCH_NOT_FULL_FANTASY_CERTIFIED"
    assert card["qualified_production_model"] is False
    assert "deployment" not in card
    assert card["card_id"] == card["card_id"][:32]
    loaded = load_model_card(card, base_directory=tmp_path)
    assert loaded == card
    json.dumps(card, allow_nan=False)


def test_card_detects_changed_bytes_and_bad_declared_hash(tmp_path):
    model, evidence = tmp_path / "model.json", tmp_path / "evidence.json"
    write_json(model, {"weights": [1]})
    write_json(evidence, {"players": []})
    card = build_local_model_card(
        source_revision="a" * 40, cohort="female_ODI", format_name="ODI", gender="female",
        model_path=model, evidence_path=evidence, archive_sha256="b" * 64,
        feature_schema={"version": "v1", "fields": ["bowler"]},
        chronology={"train_end": "2024-01-01", "calibration_end": "2025-01-01", "test_end": "2026-01-01"},
        metrics={"test_log_loss": 1.4}, validation_status="TRAINED_UNVERIFIED",
    )
    model.write_text('{"weights":[2]}')
    with pytest.raises(ValueError, match="model artifact checksum mismatch"):
        load_model_card(card, base_directory=tmp_path)
    with pytest.raises(ValueError, match="archive SHA"):
        build_local_model_card(
            source_revision="a" * 40, cohort="female_ODI", format_name="ODI", gender="female",
            model_path=model, evidence_path=evidence, archive_sha256="bad",
            feature_schema={"version": "v1", "fields": ["bowler"]},
            chronology={"train_end": "2024-01-01", "calibration_end": "2025-01-01", "test_end": "2026-01-01"},
            metrics={"test_log_loss": 1.4}, validation_status="TRAINED_UNVERIFIED",
        )


def test_card_rejects_leaking_chronology_nonfinite_metrics_and_format_conflicts(tmp_path):
    model, evidence = tmp_path / "m", tmp_path / "e"
    model.write_text("{}")
    evidence.write_text("{}")
    with pytest.raises(ValueError, match="chronological"):
        build_local_model_card(
            source_revision="a" * 40, cohort="male_ODI", format_name="ODI", gender="male",
            model_path=model, evidence_path=evidence, archive_sha256="a" * 64,
            feature_schema={"version": "v1", "fields": ["bowler"]},
            chronology={"train_end": "2025-01-01", "calibration_end": "2024-01-01", "test_end": "2026-01-01"},
            metrics={"test_log_loss": 1.4}, validation_status="TRAINED_UNVERIFIED",
        )
    with pytest.raises(ValueError, match="finite"):
        build_local_model_card(
            source_revision="a" * 40, cohort="male_ODI", format_name="ODI", gender="male",
            model_path=model, evidence_path=evidence, archive_sha256="a" * 64,
            feature_schema={"version": "v1", "fields": ["bowler"]},
            chronology={"train_end": "2024-01-01", "calibration_end": "2025-01-01", "test_end": "2026-01-01"},
            metrics={"test_log_loss": float("inf")}, validation_status="TRAINED_UNVERIFIED",
        )
    with pytest.raises(ValueError, match="[Cc]ohort"):
        build_local_model_card(
            source_revision="a" * 40, cohort="female_ODI", format_name="ODI", gender="male",
            model_path=model, evidence_path=evidence, archive_sha256="a" * 64,
            feature_schema={"version": "v1", "fields": ["bowler"]},
            chronology={"train_end": "2024-01-01", "calibration_end": "2025-01-01", "test_end": "2026-01-01"},
            metrics={"test_log_loss": 1.4}, validation_status="TRAINED_UNVERIFIED",
        )


def test_actual_retrieved_male_t20_artifact_can_be_described_without_recomputing_metrics():
    from pathlib import Path

    model = Path("/tmp/opencode/disha11-today-artifacts/male.json")
    evidence = Path("/tmp/opencode/disha11-today-artifacts/male-evidence.json")
    if not model.exists() or not evidence.exists():
        pytest.skip("Previously retrieved audit artifacts unavailable")
    artifact = json.loads(model.read_text())
    card = build_local_model_card(
        source_revision="93b763bb4ee1d189b065e3ce6e192b1daa408e42",
        cohort="male_T20", format_name="T20", gender="male",
        model_path=model, evidence_path=evidence,
        archive_sha256=artifact["archive_sha256"],
        feature_schema={"version": artifact["version"], "fields": artifact["features"]},
        chronology={"train_end": artifact["train_end"], "calibration_end": artifact["calibration_end"], "test_end": artifact["as_of"]},
        metrics={"test_log_loss": artifact["metrics"]["test"]["log_loss"],
                 "baseline_log_loss": artifact["metrics"]["test"]["frequency_baseline_log_loss"]},
        validation_status="ORIGINAL_METADATA_NOT_RECOMPUTED_RESEARCH_ONLY",
    )
    assert card["model"]["artifact_sha256"].startswith("52ab99b95648")
    assert card["metrics"]["test_log_loss"] == pytest.approx(1.5989782025449488)
