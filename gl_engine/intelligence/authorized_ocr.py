"""Authorized screenshot ingestion with explicit human review and provenance.

OCR output is unverified until an operator reviews it. It never upgrades a
screenshot to official platform-observed ownership, points, or contest results.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from .evidence_ingestion import SCHEMA, source_snapshot, validate_envelope

MAX_IMAGE_BYTES = 8_000_000
IMAGE_TYPES = {"image/png": b"\x89PNG\r\n\x1a\n", "image/jpeg": b"\xff\xd8\xff"}


def _content_type(raw: bytes) -> str:
    for kind, prefix in IMAGE_TYPES.items():
        if raw.startswith(prefix):
            return kind
    raise ValueError("Only PNG or JPEG screenshots are supported")


def ocr_text(image: bytes, *, engine=None) -> dict:
    """Run a caller-provided authorized OCR engine and retain its confidence."""
    if not isinstance(image, bytes) or not 1 <= len(image) <= MAX_IMAGE_BYTES:
        raise ValueError("Screenshot must contain 1-8000000 bytes")
    content_type = _content_type(image)
    if engine is None:
        try:
            import pytesseract
            from PIL import Image
            import io
            if shutil.which(pytesseract.pytesseract.tesseract_cmd) is None:
                raise RuntimeError("OCR engine unavailable; install approved local OCR support")
            def default_engine(value):
                try:
                    return pytesseract.image_to_string(Image.open(io.BytesIO(value)))
                except Image.UnidentifiedImageError as exc:
                    raise ValueError("Invalid or unreadable PNG/JPEG screenshot") from exc
                except pytesseract.TesseractNotFoundError as exc:
                    raise RuntimeError("OCR engine unavailable; install approved local OCR support") from exc
            engine = default_engine
        except ImportError as exc:
            raise RuntimeError("OCR engine unavailable; install approved local OCR support") from exc
    text = engine(image)
    if not isinstance(text, str) or not text.strip() or len(text) > 100_000:
        raise ValueError("OCR produced no usable bounded text")
    return {"text": text, "content_type": content_type,
            "source_image_sha256": hashlib.sha256(image).hexdigest(),
            "ocr_status": "UNREVIEWED_NOT_VERIFIED"}


def reviewed_document(ocr: dict, *, match_id: str, platform: str, source_url: str,
                      retrieved_at: str, players: list[dict], reviewer: str,
                      license_note: str, kind: str = "CALLER_ATTESTED") -> dict:
    """Require explicit reviewer identity before accepting OCR-derived fields."""
    if ocr.get("ocr_status") != "UNREVIEWED_NOT_VERIFIED":
        raise ValueError("Unreviewed OCR input required")
    if not isinstance(reviewer, str) or not reviewer.strip():
        raise ValueError("Authorized human reviewer required")
    source = source_snapshot(source_url=source_url, raw=bytes.fromhex(ocr["source_image_sha256"]),
                              retrieved_at=retrieved_at, content_type=ocr["content_type"],
                              license_note=license_note)
    document = {"schema": SCHEMA, "kind": kind, "match_id": match_id,
                "platform": platform, "observed_at": retrieved_at,
                "source": source, "players": players}
    result = validate_envelope(document)
    return {**result, "evidence_status": "REVIEWED_CALLER_ATTESTED_NOT_INDEPENDENTLY_VERIFIED",
            "reviewer": reviewer.strip(), "ocr_source_sha256": ocr["source_image_sha256"]}
