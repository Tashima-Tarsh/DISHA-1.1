import json
from io import BytesIO

import pytest

from gl_engine.intelligence.model_inventory import resolve_prefix, validate_manifest


SHA = "a" * 64
PREFIX = "models/v1/source/build/job/male/T20"


def manifest(fmt="T20"):
    return {"status": "DELIVERY_RESEARCH_ARTIFACT_VALIDATED_NOT_FULL_FANTASY_CERTIFICATION",
            "source_sha256": SHA, "code_revision": "build",
            "model": {"gender": "male", "format": fmt, "archive_sha256": "b" * 64},
            "evidence": {"gender": "male", "format": fmt, "archive_sha256": "c" * 64}}


class S3:
    def __init__(self, document):
        self.document = document

    def get_object(self, *, Bucket, Key):
        if Key.endswith("manifest.json"):
            return {"Body": BytesIO(json.dumps(self.document).encode())}
        return {"Body": BytesIO(json.dumps({"models": {"male_ODI": {
            "model_key": PREFIX + "/model.json", "evidence_key": PREFIX + "/evidence.json",
            "manifest_key": PREFIX + "/manifest.json", "spell_key": "models/v1/source/policy/male-T20.json"}}}).encode())}

    def head_object(self, **kwargs):
        return {}


def test_od_resolution_does_not_use_t20_model():
    with pytest.raises(ValueError, match="format mismatch"):
        resolve_prefix(S3(manifest()), "bucket", "inventory", gender="male", match_format="ODI", source_sha256=SHA)


def test_valid_registry_binding_and_evidence_path():
    binding = resolve_prefix(S3(manifest("ODI")), "bucket", "inventory", gender="male", match_format="ODI", source_sha256=SHA)
    assert binding.match_format == "ODI"
    assert binding.cohort == "male_ODI"


def test_t20f_manifest_alias_is_normalized():
    record = manifest("T20F")
    binding = validate_manifest(record, gender="male", match_format="T20", source_sha256=SHA, prefix=PREFIX)
    assert binding.match_format == "T20"


def test_legacy_formatless_manifest_uses_validated_registry_cohort():
    record = manifest()
    record["model"].pop("format")
    record["evidence"].pop("format")
    binding = validate_manifest(record, gender="male", match_format="T20", source_sha256=SHA,
                                prefix=PREFIX, registry_format="T20")
    assert binding.match_format == "T20"
    with pytest.raises(ValueError, match="format mismatch"):
        validate_manifest(record, gender="male", match_format="ODI", source_sha256=SHA,
                          prefix=PREFIX, registry_format="T20")


def test_checksum_and_revision_must_match():
    bad = manifest()
    bad["code_revision"] = "other"
    with pytest.raises(ValueError, match="code revision"):
        validate_manifest(bad, gender="male", match_format="T20", source_sha256=SHA, prefix=PREFIX)
    bad = manifest()
    bad["evidence"]["archive_sha256"] = "bad"
    with pytest.raises(ValueError, match="checksum"):
        validate_manifest(bad, gender="male", match_format="T20", source_sha256=SHA, prefix=PREFIX)
