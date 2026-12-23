"""Bounded chronological reconstruction of fantasy targets from real scorecards.

Outputs are reconstructed under the current dated profile, not historical
platform-observed points, ownership, or contest outcomes.
"""
from __future__ import annotations

import hashlib
import json
import zipfile
from datetime import date
from pathlib import Path

from ..historical_replay import replay_match


def reconstruct_document(match_id: str, raw: bytes, *, roles: dict,
                         run_out_directness: str = "indirect") -> dict:
    """Reconstruct one match with explicit roles and fielding convention."""
    if run_out_directness not in ("indirect", "direct"):
        raise ValueError("Explicit run-out attribution convention required")
    document = json.loads(raw)
    info = document["info"]
    registry = info["registry"]["people"]
    participants = {name for team in info.get("players", {}).values() for name in team}
    if not participants or not participants.issubset(roles):
        raise ValueError("Every playing participant needs an explicit platform role")
    if any(roles[name] not in ("WK", "BAT", "AR", "BOWL") for name in participants):
        raise ValueError("Unknown platform role")
    participation = {registry[name]: True for name in participants}
    role_ids = {registry[name]: roles[name] for name in participants}
    replay = replay_match(document, participation=participation, roles=role_ids)
    if replay["unsupported_events"]:
        raise ValueError("Unsupported delivery evidence prevents exact reconstruction")
    if replay["fantasy_scoring_status"] != "RECONSTRUCTED_CURRENT_PROFILE_NOT_PLATFORM_GROUND_TRUTH":
        raise ValueError("No supported scoring profile for this match")
    return {
        "match_id": match_id,
        "match_date": max(info["dates"]),
        "gender": info["gender"],
        "format": replay["format"],
        "competition": info.get("event", {}).get("name"),
        "toss": info.get("toss"),
        "confirmed_xi": info.get("players"),
        "player_points": replay["fantasy_points"],
        "run_out_attribution": run_out_directness.upper(),
        "status": "RECONSTRUCTED_CURRENT_PROFILE_NOT_PLATFORM_GROUND_TRUTH",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
    }


def build_corpus(source: str | Path, *, roles_by_match: dict, before: str | None = None,
                 output: str | Path | None = None) -> dict:
    """Build a bounded chronological corpus with explicit eligible-match roles."""
    if not isinstance(roles_by_match, dict) or not roles_by_match:
        raise ValueError("Explicit per-match roster roles required")
    if before is not None:
        date.fromisoformat(before)
    source = Path(source)
    rows, rejected = [], []
    with zipfile.ZipFile(source) as archive:
        for name in archive.namelist():
            match_id = Path(name).stem
            if match_id not in roles_by_match or not name.endswith(".json"):
                continue
            raw = archive.read(name)
            info = json.loads(raw)["info"]
            if before is not None and max(info["dates"]) >= before:
                continue
            try:
                rows.append(reconstruct_document(match_id, raw, roles=roles_by_match[match_id]))
            except (ValueError, KeyError, TypeError) as exc:
                rejected.append({"match_id": match_id, "error": str(exc)})
    if not rows:
        raise ValueError("No eligible reconstructed matches")
    rows.sort(key=lambda row: (row["match_date"], row["match_id"]))
    manifest = {
        "schema": "disha.reconstructed-fantasy-corpus.v1",
        "source_archive_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
        "match_count": len(rows),
        "player_match_rows": sum(len(row["player_points"]) for row in rows),
        "rejected_matches": rejected,
        "reconstructed_not_official_platform_ground_truth": True,
        "chronologically_ordered": True,
        "rows": rows,
    }
    if output is not None:
        destination = Path(output)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(json.dumps(manifest, indent=2, allow_nan=False))
    return manifest
