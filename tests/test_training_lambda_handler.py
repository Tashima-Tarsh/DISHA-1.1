"""Regression checks for the training Lambda's S3 archive ingestion path."""
import json
import os
import tempfile
from pathlib import Path
from unittest.mock import patch

# CI does not provide the production Lambda environment. Supply test-only values
# before importing the handler; production configuration remains unchanged.
os.environ.setdefault("SOURCE_BUCKET", "disha-cricket-evidence-foundation-archive-wcey2ak5ftu1")
os.environ.setdefault("DEST_BUCKET", "disha-cricket-evidence-foundation-archive-wcey2ak5ftu1")

from internal.runtime import training_lambda_handler


def test_dependency_check_does_not_start_training_or_downloads(monkeypatch):
    monkeypatch.setattr(training_lambda_handler, "train", lambda **kwargs: (_ for _ in ()).throw(AssertionError("Training started")))
    monkeypatch.setattr(training_lambda_handler, "_download_all_zips", lambda *args: (_ for _ in ()).throw(AssertionError("Archive download started")))
    result = training_lambda_handler.handler({"action": "dependency-check"}, None)
    assert result["statusCode"] == 200
    body = json.loads(result["body"])
    assert body["status"] == "DEPENDENCIES_VERIFIED_NOT_MODEL_TRAINED"
    assert body["numpy"]


    calls = []
    monkeypatch.setattr(training_lambda_handler, "_download_all_zips", lambda *args: calls.append(args))
    received = {}
    monkeypatch.setattr(training_lambda_handler, "train", lambda **kwargs: received.update(kwargs) or {"version": "v", "status": "evaluated", "gender": "male", "as_of": "2026-01-01", "train_end": "2024-01-01", "calibration_end": "2025-01-01", "archive_sha256": "a" * 64, "counts": {}, "match_counts": {}, "metrics": {}})
    uploads = []
    monkeypatch.setattr(training_lambda_handler.S3, "put_object", lambda **kwargs: uploads.append(kwargs))
    result = training_lambda_handler.handler({"source_prefix": "cricsheet/test.zip", "dest_key": "research/test.json"}, None)
    assert result["statusCode"] == 200
    assert len(uploads) == 1
    assert uploads[0]["IfNoneMatch"] == "*"
    assert uploads[0]["Key"] == "research/test.json"
    assert json.loads(uploads[0]["Body"])["version"] == "v"
    assert calls[0][:2] == ("disha-cricket-evidence-foundation-archive-wcey2ak5ftu1", "cricsheet/test.zip")
    assert received["source"].startswith(tempfile.gettempdir())


def test_download_all_zips_extracts_cricsheet(tmp_path):
    archive = tmp_path / "matches.zip"
    import zipfile
    with zipfile.ZipFile(archive, "w") as output:
        output.writestr("123.json", json.dumps({"info": {"dates": ["2026-01-01"]}, "innings": []}))
    download_dir = tmp_path / "download"
    download_dir.mkdir()
    with patch.object(training_lambda_handler, "_list_source_zips", return_value=["matches.zip"]), patch.object(training_lambda_handler, "_download_s3_object", side_effect=lambda bucket, key, path: __import__("shutil").copyfile(archive, path)):
        training_lambda_handler._download_all_zips("bucket", "prefix", str(download_dir))
    assert json.loads((download_dir / "123.json").read_text())["info"]["dates"] == ["2026-01-01"]
