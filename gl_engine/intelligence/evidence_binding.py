"""Reject stale saved analysis when material match or contest evidence changes."""
from __future__ import annotations

import hashlib

from .research_records import canonical


def _pool_fingerprint(pool):
    if not isinstance(pool, list):
        raise ValueError("Player pool required")
    rows = []
    for player in pool:
        if not isinstance(player, dict):
            raise ValueError("Player pool row required")
        rows.append({key: player.get(key) for key in ("id", "role", "side", "credits", "ownership", "captain_ownership", "vice_ownership", "eligible")})
    return hashlib.sha256(canonical(sorted(rows, key=lambda row: row["id"] or ""))).hexdigest()


def bind_analysis(record, *, fixture, pool, rules):
    """Reject stale analysis without blocking a fresh cricket prediction run."""
    if not isinstance(record, dict) or record.get("kind") != "analysis":
        raise ValueError("Saved analysis record required")
    request = record.get("request", {})
    if request.get("fixture") != fixture:
        raise ValueError("Saved analysis fixture is stale; rerun match analysis")
    if not isinstance(pool, list) or not isinstance(rules, dict):
        raise ValueError("Current player pool and contest rules required")
    if rules != request.get("rules"):
        raise ValueError("Saved analysis contest rules are stale; rerun analysis")
    return {"analysis_id": record["record_id"], "pool_sha256": _pool_fingerprint(pool), "stale": False}
