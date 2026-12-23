import pytest

from gl_engine.intelligence.authorized_ocr import ocr_text, reviewed_document


def test_authorized_ocr_requires_review_and_preserves_attestation():
    # Small valid PNG signature; OCR engine is injected, not an external service.
    result = ocr_text(b"\x89PNG\r\n\x1a\nexample", engine=lambda _: "Captain 10% VC 5%")
    assert result["ocr_status"] == "UNREVIEWED_NOT_VERIFIED"
    document = reviewed_document(result, match_id="match-1", platform="Dream11",
        source_url="https://operator.example.com/authorized-screenshot",
        retrieved_at="2026-12-23T10:00:00Z",
        players=[{"player_id": "p1", "captain_pct": 10, "vice_captain_pct": 5}],
        reviewer="operator", license_note="Operator-authorized screenshot")
    assert document["evidence_status"].startswith("REVIEWED_CALLER_ATTESTED")
    assert document["source"]["sha256"]


def test_ocr_does_not_accept_unknown_image_or_unreviewed_claim():
    with pytest.raises(ValueError, match="PNG or JPEG"):
        ocr_text(b"not-an-image", engine=lambda _: "text")
    with pytest.raises(RuntimeError, match="OCR engine unavailable"):
        ocr_text(b"\x89PNG\r\n\x1a\nexample", engine=None)
