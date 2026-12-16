from io import BytesIO
from urllib.parse import quote_from_bytes
from zipfile import ZipFile

import pytest

from gl_engine.intelligence import ingest_cricsheet as archive


def zip_bytes(entries):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as zf:
        for name, value in entries:
            zf.writestr(name, value)
    return buffer.getvalue()


def write_zip(path, entries):
    path.write_bytes(zip_bytes(entries))
    return path


def test_fetch_checks_real_zip_and_preserves_existing_bytes(tmp_path):
    path = tmp_path / "new.zip"
    raw = zip_bytes([("1.json", b'{"info":{}}')])
    url = "data:application/zip," + quote_from_bytes(raw)
    report = archive.fetch_archive(url, path, source_name="synthetic")
    assert report["match_members"] == 1
    assert path.read_bytes() == raw
    assert not list(tmp_path.glob(".cricsheet-*"))
    with pytest.raises(FileExistsError):
        archive.fetch_archive(url, path, source_name="synthetic")
    with pytest.raises(ValueError, match="ZIP"):
        archive.fetch_archive("data:application/zip,PKbad", tmp_path / "bad.zip", source_name="synthetic")
    assert not (tmp_path / "bad.zip").exists()


def test_archive_manifest_distinguishes_corrections_from_absent_records(tmp_path):
    old = write_zip(tmp_path / "old.zip", [("1.json", b"old"), ("2.json", b"same"), ("3.json", b"missing")])
    new = write_zip(tmp_path / "new.zip", [("1.json", b"corrected"), ("2.json", b"same"), ("4.json", b"new")])
    previous, current = archive.archive_match_manifest(old), archive.archive_match_manifest(new)
    assert archive.compare_archive_manifests(previous, current) == {
        "new": ["4"], "changed": ["1"], "unchanged": ["2"], "removed": None, "scope": "INCREMENTAL_ONLY"}
    assert archive.compare_archive_manifests(previous, current, full_snapshot=True)["removed"] == ["3"]


@pytest.mark.parametrize("entries, message", [
    ([("folder/1.json", b"a"), ("other/1.json", b"b")], "Duplicate"),
    ([("../1.json", b"a")], "Unsafe"),
    ([("README.txt", b"a")], "no numbered"),
])
def test_archive_rejects_invalid_member_layout(tmp_path, entries, message):
    with pytest.raises(ValueError, match=message):
        archive.archive_match_manifest(write_zip(tmp_path / "bad.zip", entries))


def test_recent_feed_respects_explicit_window_and_scope(monkeypatch, tmp_path):
    monkeypatch.setattr(archive, "fetch_archive", lambda url, dest, **kwargs: {"url": url, **kwargs})
    report = archive.fetch_recent_archive(7, tmp_path / "delta.zip")
    assert report["url"].endswith("/recently_added_7_json.zip")
    assert report["scope"] == "INCREMENTAL_ONLY"
    assert archive.fetch_recent_archive(30, tmp_path / "delta.zip", basis="played")["url"].endswith("/recently_played_30_json.zip")
    with pytest.raises(ValueError, match="days"):
        archive.fetch_recent_archive(31, tmp_path / "delta.zip")
