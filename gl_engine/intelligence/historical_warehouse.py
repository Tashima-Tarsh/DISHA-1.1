"""Historical registry identities and evidence-quality checks.

Cricsheet people.csv supplies stable identifiers and provider keys. No name-only
match is promoted to an exact cross-provider identity.
"""
from __future__ import annotations

from collections import Counter
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import re
import urllib.request


def registry_index(people_csv: bytes) -> dict[str, dict]:
    """Return identifier -> provider-reference mapping from the real CSV schema."""
    rows = csv.DictReader(io.StringIO(people_csv.decode("utf-8-sig")))
    result = {}
    for row in rows:
        identifier = row.get("identifier", "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", identifier):
            continue
        if identifier in result:
            raise ValueError("Duplicate registry identifier")
        result[identifier] = {
            "unique_name": row.get("unique_name") or row.get("name"),
            "espncricinfo_id": row.get("key_cricinfo") or row.get("espncricinfo") or None,
            "cricbuzz_id": row.get("key_cricbuzz") or row.get("cricbuzz") or None,
        }
    return result


def map_player(detail_player: dict, registry: dict[str, dict]) -> dict:
    """Use a stable provider ID first; otherwise leave identity unresolved."""
    player_id = str(detail_player.get("id") or detail_player.get("objectId") or "")
    matches = [identifier for identifier, row in registry.items()
               if str(row.get("espncricinfo_id")) == player_id]
    return {
        "provider_id": player_id or None,
        "name": detail_player.get("name") or detail_player.get("longName"),
        "registry_identifier": matches[0] if len(matches) == 1 else None,
        "mapping_status": "EXACT_PROVIDER_ID" if len(matches) == 1 else "UNRESOLVED",
    }


def quality_report(details: list[dict], registry: dict[str, dict] | None = None) -> dict:
    """Report bounded ingestion quality without equating absence with failure."""
    counts = Counter()
    mapped, unresolved = 0, 0
    for detail in details:
        counts[detail.get("provider", "UNKNOWN")] += 1
        for name in (detail.get("playing_xi") or {}).values():
            for player in name:
                outcome = map_player(player, registry or {})
                exact = (outcome["mapping_status"] == "EXACT_PROVIDER_ID" or
                         (player.get("identity_status") == "EXACT_PROVIDER_ID" and
                          player.get("cricinfo_id_attested") is True and
                          bool(re.fullmatch(r"[A-Za-z0-9_-]{1,80}", str(player.get("canonical_id") or "")))))
                mapped += exact
                unresolved += not exact
    return {
        "schema": "disha.historical-quality.v1",
        "status": "OBSERVED",
        "providers": dict(counts),
        "scorecards": sum(bool((d.get("evidence") or {}).get("scorecard")) for d in details),
        "confirmed_xi_fixtures": sum(d.get("playing_xi") is not None for d in details),
        "exact_provider_identity_mappings": mapped,
        "unresolved_identity_mappings": unresolved,
        "observed_at": datetime.now(timezone.utc).isoformat(),
    }


def fetch_registry(url: str = "https://cricsheet.org/register/people.csv") -> dict[str, dict]:
    request = urllib.request.Request(url, headers={"User-Agent": "DISHA-Cricket-Research/1.0"})
    with urllib.request.urlopen(request, timeout=30) as response:
        if response.geturl() != url:
            raise ValueError("Unexpected registry redirect")
        payload = response.read(16 * 1024 * 1024 + 1)
    if len(payload) > 16 * 1024 * 1024:
        raise ValueError("Registry exceeds configured bound")
    return registry_index(payload)


def quality_digest(report: dict) -> str:
    return hashlib.sha256(json.dumps(report, sort_keys=True).encode()).hexdigest()
