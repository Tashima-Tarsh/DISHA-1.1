"""Registry-backed gender/format model resolution for research inference."""
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelBinding:
    cohort: str
    prefix: str
    manifest: dict

    @property
    def match_format(self):
        return self.cohort.rsplit("_", 1)[1]

    @property
    def as_of(self):
        return self.manifest["model"]["as_of"]


def cohort(gender, match_format):
    if gender not in ("male", "female"):
        raise ValueError("gender must be male or female")
    if match_format not in ("T20", "ODI"):
        raise ValueError("format must be T20 or ODI")
    return gender + "_" + match_format


def validate_manifest(manifest, *, gender, match_format, source_sha256, prefix, registry_format=None):
    if not isinstance(manifest, dict):
        raise ValueError("Model manifest required")
    if manifest.get("status") != "DELIVERY_RESEARCH_ARTIFACT_VALIDATED_NOT_FULL_FANTASY_CERTIFICATION":
        raise ValueError("Model manifest is not an evaluated research artifact")
    if manifest.get("source_sha256") != source_sha256:
        raise ValueError("Model source archive mismatch")
    if manifest.get("code_revision") != prefix.split("/")[3]:
        raise ValueError("Model code revision mismatch")
    model = manifest.get("model", {})
    evidence = manifest.get("evidence", {})
    if model.get("gender") != gender or evidence.get("gender") != gender:
        raise ValueError("Model gender mismatch")
    def canonical_format(value):
        return "T20" if value in ("T20", "T20F") else value
    if registry_format is not None and model.get("format") is None and evidence.get("format") is None:
        if registry_format != match_format:
            raise ValueError("Registry cohort format mismatch")
    elif canonical_format(model.get("format")) != match_format or canonical_format(evidence.get("format")) != match_format:
        raise ValueError("Model format mismatch")
    for part in ("model", "evidence"):
        sha = manifest[part].get("archive_sha256")
        if not isinstance(sha, str) or len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("Invalid model/evidence checksum")
    return ModelBinding(cohort(gender, match_format), prefix, manifest)


def resolve_prefix(s3, bucket, inventory_key, *, gender, match_format, source_sha256):
    """Resolve only a registry-listed binding; never infer T20 from gender."""
    document = s3.get_object(Bucket=bucket, Key=inventory_key)["Body"].read()
    import json
    inventory = json.loads(document)
    record = inventory.get("models", {}).get(cohort(gender, match_format))
    registry_format = cohort(gender, match_format).rsplit("_", 1)[1]
    if record is None:
        raise KeyError("No evaluated model for requested cohort")
    prefix = record["model_key"].rsplit("/", 1)[0]
    manifest_key = record["manifest_key"]
    manifest = json.loads(s3.get_object(Bucket=bucket, Key=manifest_key)["Body"].read())
    binding = validate_manifest(manifest, gender=gender, match_format=match_format,
                                 source_sha256=source_sha256, prefix=prefix, registry_format=registry_format)
    if record["evidence_key"] != prefix + "/evidence.json":
        raise ValueError("Registry evidence path mismatch")
    for key in (record["model_key"], record["evidence_key"], record["spell_key"]):
        s3.head_object(Bucket=bucket, Key=key)
    return binding
