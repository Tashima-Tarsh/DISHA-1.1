"""AWS persistence and bounded refresh for authorized fantasy evidence."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

from .evidence_ingestion import missing_fields, persisted_record, source_snapshot, validate_envelope
from .research_records import canonical

DEFAULT_BUCKET = "disha-cricket-evidence-foundation-archive-wcey2ak5ftu1"
ALLOWED_SOURCES = {
    "https://cricsheet.org/downloads/recently_added_7_json.zip": "Cricsheet open-data scorecards",
    "https://cricsheet.org/downloads/bbl_male_json.zip": "Cricsheet open-data scorecards",
    "https://cricsheet.org/register/people.csv": "Cricsheet people registry",
    "https://www.dream11.com/cricket/fantasy/points-system": "Public Dream11 scoring reference; not contest ownership evidence",
    "https://www.dream11.com/cricket/fantasy/bbl": "Dream11 reconstructed BBL fantasy aggregates; not contest ownership evidence",
    "https://www.dream11.com/cricket/fantasy/ipl-2026": "Dream11 reconstructed IPL fantasy aggregates; not contest ownership evidence",
}


def _safe_source(url: str) -> str:
    if url not in ALLOWED_SOURCES:
        raise ValueError("Source is not in the explicitly authorized ingestion registry")
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("Exact public HTTPS source required")
    return url


def fetch_authorized(url: str, *, session=None, timeout: int = 20, max_bytes: int = 200_000_000) -> tuple[bytes, dict]:
    """Fetch only an allow-listed public source, with a byte limit and no redirects."""
    _safe_source(url)
    if type(max_bytes) is not int or not 1 <= max_bytes <= 250_000_000:
        raise ValueError("Invalid source byte limit")
    response = (session or requests).get(url, timeout=timeout, allow_redirects=False,
                                        headers={"User-Agent": "DISHA-authorized-evidence-ingestion/1.0"})
    if response.is_redirect or response.is_permanent_redirect:
        raise ValueError("Source redirects are not followed implicitly")
    response.raise_for_status()
    raw = response.content
    if len(raw) > max_bytes:
        raise ValueError("Source exceeds permitted byte limit")
    receipt = source_snapshot(source_url=url, raw=raw,
                              retrieved_at=datetime.now(timezone.utc).isoformat(),
                              content_type=response.headers.get("Content-Type", "application/octet-stream").split(";", 1)[0],
                              license_note=ALLOWED_SOURCES[url])
    return raw, receipt


def save_evidence(s3, document, *, bucket: str = DEFAULT_BUCKET, prefix: str = "fantasy-evidence/v1") -> dict:
    """Persist a new content-addressed evidence record without overwriting history."""
    record = persisted_record(document)
    raw = canonical(record)
    key = f"{prefix.strip('/')}/{record['payload']['kind'].lower()}/{record['evidence_id']}.json"
    s3.put_object(Bucket=bucket, Key=key, Body=raw, ContentType="application/json",
                  ServerSideEncryption="AES256", IfNoneMatch="*")
    return {"status": "FANTASY_EVIDENCE_PERSISTED", "bucket": bucket, "key": key,
            "evidence_id": record["evidence_id"], "evidence_sha256": hashlib.sha256(raw).hexdigest(),
            "coverage": missing_fields(record["payload"])}


def source_receipt_record(receipt: dict) -> dict:
    """Validate and return a source receipt for raw immutable retention."""
    if not isinstance(receipt, dict):
        raise ValueError("Source receipt required")
    validate_envelope({
        "schema": "disha.fantasy-evidence-envelope.v1", "kind": "RECONSTRUCTED_SCORECARD",
        "match_id": "source-validation", "platform": "source-validation",
        "observed_at": receipt["retrieved_at"], "source": receipt,
        "players": [{"player_id": "source-validation"}],
    })
    return receipt
