import pytest

from gl_engine.intelligence.evidence_ingestion_aws import fetch_authorized, save_evidence
from intelligence_tests.test_evidence_ingestion import document


class FakeResponse:
    content = b"source"
    headers = {"Content-Type": "text/plain"}
    is_redirect = False
    is_permanent_redirect = False

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse()


class FakeS3:
    def __init__(self):
        self.calls = []

    def put_object(self, **kwargs):
        self.calls.append(kwargs)


def test_only_allowlisted_public_sources_and_no_redirects():
    session = FakeSession()
    raw, receipt = fetch_authorized("https://cricsheet.org/register/people.csv", session=session)
    assert raw == b"source"
    assert receipt["sha256"]
    assert session.calls[0][1]["allow_redirects"] is False
    with pytest.raises(ValueError, match="authorized"):
        fetch_authorized("https://example.com/private", session=session)


def test_s3_write_is_content_addressed_and_conditional():
    s3 = FakeS3()
    result = save_evidence(s3, document())
    assert result["coverage"]["training_eligibility"]["fantasy_points_calibration"] is True
    assert result["coverage"]["training_eligibility"]["contest_rank_calibration"] is False
    assert s3.calls[0]["IfNoneMatch"] == "*"
    assert s3.calls[0]["ServerSideEncryption"] == "AES256"
    assert result["key"].startswith("fantasy-evidence/v1/platform_observed/")
