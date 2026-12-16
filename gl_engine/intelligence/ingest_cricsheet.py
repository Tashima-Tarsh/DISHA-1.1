"""Authorized Cricsheet archive ingestion with immutable source provenance.

Independent implementation of incremental-feed and archive verification patterns
reviewed in CricketLogic downloader.py (39ea212ae5b52178831644488e7aca75df5c5299),
openIPL scripts/fetcher.py (36fb685a8a829ab9f276d0d58e1753e73ebd3727),
and Ultimate Ball-by-Ball Dataset cricket_pipeline/verify.py
(bdd5d7318483d4160c38f6f45af689fb430fcd81). No upstream service dependencies.
"""
import hashlib
import io
import os
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath
import re
import tempfile
from urllib.request import Request, urlopen
import zipfile

CRICSHEET_DOWNLOADS = "https://cricsheet.org/downloads"
RECENT_FEED_DAYS = (2, 7, 30)


def _match_members(archive, *, max_members=100_000, max_uncompressed_bytes=4_000_000_000):
    """Validate ZIP metadata before reading any match members; no extraction."""
    entries = archive.infolist()
    if len(entries) > max_members or sum(e.file_size for e in entries) > max_uncompressed_bytes:
        raise ValueError("ZIP exceeds configured expansion budget")
    members = {}
    for entry in entries:
        path = PurePosixPath(entry.filename)
        if path.is_absolute() or ".." in path.parts or "\\" in entry.filename:
            raise ValueError("Unsafe ZIP member path")
        if entry.is_dir() or not re.fullmatch(r"[0-9]+\.json", path.name):
            continue
        match_id = path.stem
        if match_id in members:
            raise ValueError("Duplicate match ID in ZIP: " + match_id)
        members[match_id] = entry
    if not members:
        raise ValueError("ZIP contains no numbered Cricsheet match JSON files")
    return members


def _inspect_zip(raw):
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as archive:
            return len(_match_members(archive))
    except zipfile.BadZipFile as exc:
        raise ValueError("Expected a valid Cricsheet ZIP archive") from exc


def fetch_archive(url, destination, *, source_name, expected_gender=None, max_bytes=200_000_000):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        raise FileExistsError(f"Refusing to overwrite evidence: {destination}")
    request = Request(url, headers={"User-Agent": "DISHA-1.1 research/1.0"})
    with urlopen(request, timeout=60) as response:
        raw = response.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError("Archive exceeds configured budget")
    count = _inspect_zip(raw)
    # Publish only a fully written file. A concurrent publisher cannot overwrite
    # an immutable destination: link fails if the destination already exists.
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".cricsheet-", delete=False) as tmp:
        temporary = Path(tmp.name)
        try:
            tmp.write(raw)
            tmp.flush()
            os.fsync(tmp.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.link(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)
    return {"source": source_name, "url": url, "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "local_path": str(destination), "expected_gender": expected_gender,
            "match_members": count, "validation": "ZIP_STRUCTURE_CHECKED",
            "license": "Cricsheet data; source-specific attribution required"}


def fetch_recent_archive(days, destination, *, basis="added", max_bytes=200_000_000):
    """Explicit source windows: addition dates also include historical corrections.

    This does not imply that a recent feed is complete for a stale warehouse.
    """
    if type(days) is not int or days not in RECENT_FEED_DAYS:
        raise ValueError("Recent feed days must be 2, 7 or 30")
    if basis not in {"added", "played"}:
        raise ValueError("Recent feed basis must be added or played")
    name = f"recently_{basis}_{days}"
    result = fetch_archive(f"{CRICSHEET_DOWNLOADS}/{name}_json.zip", destination,
                           source_name=name, max_bytes=max_bytes)
    return {**result, "feed_days": days, "feed_basis": basis, "scope": "INCREMENTAL_ONLY"}


def archive_match_manifest(path, *, max_member_bytes=20_000_000):
    """Hash actual member bytes, verifying CRC while reading; never extract files."""
    result = {}
    try:
        with zipfile.ZipFile(path) as archive:
            members = _match_members(archive)
            for match_id, member in sorted(members.items()):
                if member.file_size > max_member_bytes:
                    raise ValueError("Match member exceeds configured budget: " + match_id)
                digest = hashlib.sha256()
                with archive.open(member) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        digest.update(block)
                result[match_id] = digest.hexdigest()
    except zipfile.BadZipFile as exc:
        raise ValueError("Invalid ZIP or corrupted match member") from exc
    return result


def compare_archive_manifests(previous, current, *, full_snapshot=False):
    """Distinguish new, corrected and unchanged source records.

    A recent feed cannot prove removal of records from an earlier full archive.
    No file or historical record is modified.
    """
    old, new = set(previous), set(current)
    shared = old & new
    return {
        "new": sorted(new - old),
        "changed": sorted(mid for mid in shared if previous[mid] != current[mid]),
        "unchanged": sorted(mid for mid in shared if previous[mid] == current[mid]),
        "removed": sorted(old - new) if full_snapshot else None,
        "scope": "FULL_SNAPSHOT" if full_snapshot else "INCREMENTAL_ONLY",
    }
