"""Hash-pinned research candidate selection for live matchday inference.

The incumbent remains the default. Model and evidence archive digests are
separate because their builders use different digest algorithms. Both exact
object hashes, source cohort, format and cutoff dates must agree with the
frozen registry before any simulated delivery is generated.
"""
from datetime import date
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

REGISTRY = Path(__file__).with_name("matchday_candidates.json")
BUCKET = "disha11-cricket-data-prod"
MAX_BYTES = 64 * 1024 * 1024
SHA = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[a-z0-9-]{1,80}")


def _object(spec):
    if not isinstance(spec, dict):
        raise ValueError("Candidate object metadata required")
    uri = urlsplit(spec["uri"])
    if (uri.scheme != "s3" or uri.netloc != BUCKET or uri.query or uri.fragment
            or not uri.path.startswith("/gl_research/runs/retraining/")
            or ".." in uri.path.split("/") or not uri.path.endswith(".json")):
        raise ValueError("Candidate URI outside approved research archive")
    if (not SHA.fullmatch(spec["sha256"]) or not SHA.fullmatch(spec["archive_sha256"])
            or type(spec["bytes"]) is not int or not 0 < spec["bytes"] <= MAX_BYTES):
        raise ValueError("Invalid candidate digest or size")
    return uri.netloc, uri.path.lstrip("/")


def registry(path=REGISTRY):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("schema") != "disha.matchday-candidates.v1" or not isinstance(data.get("models"), dict):
        raise ValueError("Invalid candidate registry")
    for identity, spec in data["models"].items():
        if not ID.fullmatch(identity) or spec["gender"] not in ("male", "female") or spec["format"] not in ("T20", "ODI"):
            raise ValueError("Invalid candidate scope")
        if spec["status"] != "CHRONOLOGICALLY_EVALUATED_RESEARCH_CANDIDATE":
            raise ValueError("Unexpected candidate status")
        if spec["competition"] not in (None, "BBL"):
            raise ValueError("Unsupported competition binding")
        if date.fromisoformat(spec["evidence"]["as_of"]) != date.fromisoformat(spec["as_of"]):
            raise ValueError("Candidate/evidence cutoff mismatch")
        _object(spec["model"])
        _object(spec["evidence"])
    return data["models"]


def catalog():
    return {"schema": "disha.matchday-candidates.catalog.v1",
            "incumbent_default": True, "scientific_certification": False,
            "models": [{"id": key, **{k: item[k] for k in
                       ("gender", "format", "competition", "as_of", "status")},
                       "model_sha256": item["model"]["sha256"],
                       "evidence_sha256": item["evidence"]["sha256"]}
                       for key, item in registry().items()]}


def automatic(gender, match_format, competition, match_date):
    """Choose the newest eligible same-scope candidate; never use future evidence."""
    fmt = "T20" if match_format == "IT20" else match_format
    is_bbl = (competition or "").strip().upper() in ("BBL", "BIG BASH LEAGUE")
    eligible = [(key, spec) for key, spec in registry().items()
                if spec["gender"] == gender and spec["format"] == fmt
                and date.fromisoformat(spec["as_of"]) < match_date
                and (spec["competition"] is None or is_bbl)]
    # League-specific verified artifact takes precedence, then historical cutoff.
    return max(eligible, key=lambda item: (item[1]["competition"] == "BBL",
               item[1]["as_of"], item[0]))[0] if eligible else None


def select(identity, *, gender, match_format, competition, match_date):
    if not isinstance(identity, str):
        raise ValueError("Research model_candidate must be a registered ID")
    model = registry().get(identity)
    if model is None:
        raise ValueError("Unknown research model_candidate")
    match_format = "T20" if match_format == "IT20" else match_format
    if model["gender"] != gender or model["format"] != match_format:
        raise ValueError("Research candidate gender/format mismatch")
    if model["competition"] == "BBL" and (competition or "").strip().upper() not in ("BBL", "BIG BASH LEAGUE"):
        raise ValueError("BBL candidate requires BBL competition")
    if match_date <= date.fromisoformat(model["as_of"]):
        raise ValueError("Fixture must follow research candidate cutoff")
    return model


def _download(s3, spec, destination):
    bucket, key = _object(spec)
    response = s3.get_object(Bucket=bucket, Key=key)
    body = response["Body"]
    try:
        if response["ContentLength"] != spec["bytes"]:
            raise ValueError("Candidate object byte count differs")
        digest, total = hashlib.sha256(), 0
        with Path(destination).open("wb") as f:
            while True:
                block = body.read(1024 * 1024)
                if not block:
                    break
                total += len(block)
                if total > spec["bytes"]:
                    raise ValueError("Candidate exceeds pinned size")
                digest.update(block)
                f.write(block)
        if total != spec["bytes"] or digest.hexdigest() != spec["sha256"]:
            raise ValueError("Candidate object digest mismatch")
    except Exception:
        Path(destination).unlink(missing_ok=True)
        raise
    finally:
        body.close()


def materialize(s3, identity, *, fixture, competition, directory):
    """Download both allow-listed objects, validate their actual loader semantics."""
    from .delivery import load_model
    from .evidence import load_evidence
    scope = select(identity, gender=fixture.gender, match_format=fixture.format,
                   competition=competition, match_date=fixture.match_date)
    stem = fixture.gender if fixture.format in ("T20", "IT20") else fixture.gender + "-" + fixture.format
    root = Path(directory)
    model_path, evidence_path = root / (stem + ".json"), root / (stem + "-evidence.json")
    _download(s3, scope["model"], model_path)
    _download(s3, scope["evidence"], evidence_path)
    model = load_model(model_path)
    evidence = load_evidence(evidence_path)
    if (model.artifact["archive_sha256"] != scope["model"]["archive_sha256"]
            or evidence.data["archive_sha256"] != scope["evidence"]["archive_sha256"]
            or model.artifact["as_of"] != scope["as_of"]
            or evidence.data["as_of"] != scope["evidence"]["as_of"]
            or model.artifact["gender"] != scope["gender"]
            or evidence.data["gender"] != scope["gender"]
            or model.match_format != scope["format"] or evidence.match_format != scope["format"]):
        raise ValueError("Candidate model/evidence provenance mismatch")
    evidence.require_prior(fixture.match_date)
    return {"id": identity, "status": "HASH_VERIFIED_RESEARCH_CANDIDATE",
            "as_of": scope["as_of"], "model_sha256": scope["model"]["sha256"],
            "evidence_sha256": scope["evidence"]["sha256"],
            "production_promoted": False, "independent_qualification": False}
