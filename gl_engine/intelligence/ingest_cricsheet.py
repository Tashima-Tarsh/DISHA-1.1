"""Authorized Cricsheet archive ingestion with immutable source provenance."""
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen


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
    if not raw.startswith(b"PK"):
        raise ValueError("Expected a Cricsheet ZIP archive")
    destination.write_bytes(raw)
    return {"source": source_name, "url": url, "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw), "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "local_path": str(destination), "expected_gender": expected_gender,
            "license": "Cricsheet data; source-specific attribution required"}
