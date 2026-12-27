"""Release-bound S3 object integrity, separate from training-data provenance.

A model's internal archive_sha256 identifies its training archive, not the bytes
of model.json. Simulation workers require exact object versions and SHA-256
values published by the reviewed worker release; model selection never changes.
"""
import hashlib
import json

from .model_inventory import cohort, resolve_prefix

MAX_ARTIFACT_BYTES = 128_000_000
SCHEMA = "disha.simulation-model-integrity.v1"
COHORTS = (("male", "T20"), ("female", "T20"), ("male", "ODI"), ("female", "ODI"))


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build_integrity(s3, bucket, *, inventory_key, source_sha256, source_revision):
    """Hash exact existing artifact bytes without uploading or promoting a model."""
    inventory_raw = s3.get_object(Bucket=bucket, Key=inventory_key)["Body"].read()
    inventory = json.loads(inventory_raw)
    models = {}
    for gender, match_format in COHORTS:
        name = cohort(gender, match_format)
        binding = resolve_prefix(s3, bucket, inventory_key, gender=gender,
            match_format=match_format, source_sha256=source_sha256)
        record = inventory["models"][name]
        manifest_raw = s3.get_object(Bucket=bucket, Key=record["manifest_key"])["Body"].read()
        artifacts = {}
        for part in ("model", "evidence"):
            response = s3.get_object(Bucket=bucket, Key=record[part + "_key"])
            raw = response["Body"].read(MAX_ARTIFACT_BYTES + 1)
            if len(raw) > MAX_ARTIFACT_BYTES:
                raise ValueError("Model/evidence artifact exceeds staging limit")
            # Preserve semantic validation against the immutable manifest while
            # recording an independent digest for transport/object integrity.
            if part == "model":
                from .delivery import load_model
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".json") as stream:
                    stream.write(raw)
                    stream.flush()
                    artifact = load_model(stream.name).artifact
                if artifact.get("archive_sha256") != binding.manifest["model"].get("archive_sha256"):
                    raise ValueError("Model training provenance mismatch")
            else:
                from .evidence import load_evidence
                import tempfile
                with tempfile.NamedTemporaryFile(suffix=".json") as stream:
                    stream.write(raw)
                    stream.flush()
                    document = load_evidence(stream.name).data
                if document.get("archive_sha256") != binding.manifest["evidence"].get("archive_sha256"):
                    raise ValueError("Evidence training provenance mismatch")
            version = response.get("VersionId")
            if not version or version == "null":
                raise ValueError("Versioned model/evidence artifacts required")
            artifacts[part] = {"key": record[part + "_key"], "version_id": version,
                               "sha256": _sha(raw), "bytes": len(raw)}
        models[name] = {"prefix": binding.prefix, "manifest_sha256": _sha(manifest_raw),
                        "artifacts": artifacts}
    return {"schema": SCHEMA, "source_revision": source_revision,
            "source_sha256": source_sha256, "inventory_key": inventory_key,
            "inventory_sha256": _sha(inventory_raw), "models": models,
            "model_selection_changed": False, "automatic_model_promotion": False}


def validate_integrity(document, *, inventory_raw, inventory_key, source_sha256,
                       source_revision, prefix, manifest_raw, gender, match_format):
    """Return exact artifact identities for one already resolved model binding."""
    if not isinstance(document, dict) or document.get("schema") != SCHEMA:
        raise ValueError("Released simulation model integrity manifest required")
    expected = {"source_revision": source_revision, "source_sha256": source_sha256,
                "inventory_key": inventory_key, "inventory_sha256": _sha(inventory_raw)}
    if any(document.get(key) != value for key, value in expected.items()):
        raise ValueError("Simulation model integrity binding mismatch")
    if document.get("model_selection_changed") is not False or document.get("automatic_model_promotion") is not False:
        raise ValueError("Simulation model integrity must not promote a model")
    name = cohort(gender, match_format)
    record = document.get("models", {}).get(name)
    if (not isinstance(record, dict) or record.get("prefix") != prefix
            or record.get("manifest_sha256") != _sha(manifest_raw)):
        raise ValueError("Simulation model integrity checksum mismatch")
    if set(document["models"]) != {cohort(g, f) for g, f in COHORTS}:
        raise ValueError("Complete four-cohort integrity manifest required")
    return record["artifacts"]
