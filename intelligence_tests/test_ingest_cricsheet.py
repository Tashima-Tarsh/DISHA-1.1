from pathlib import Path

import pytest

from gl_engine.intelligence.ingest_cricsheet import fetch_archive


def test_archive_rejects_non_zip_and_never_overwrites(tmp_path):
    with pytest.raises(ValueError, match="ZIP"):
        fetch_archive("data:text/plain,not-a-zip", tmp_path / "bad.zip", source_name="test")
    path = tmp_path / "archive.zip"
    path.write_bytes(b"PK\x03\x04")
    with pytest.raises(FileExistsError):
        fetch_archive("data:application/zip,PK%03%04", path, source_name="test")
