"""Command-line, idempotent men's BBL evidence publication and incremental updates."""
import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from .bbl_archive import build_archive, write_json


def incremental_matches(previous, current):
    """Add unseen IDs; allow only explicitly evidenced invalid-record exclusions."""
    before = {row["match_id"]: row["sha256"] for row in previous["match_index"]}
    added, changed = [], []
    for row in current["match_index"]:
        old = before.get(row["match_id"])
        if old is not None and old != row["sha256"]:
            changed.append(row["match_id"])
        elif old is None:
            added.append(row["match_id"])
    removed = set(before) - {row["match_id"] for row in current["match_index"]}
    exclusions = {row["match_id"]: row["source_sha256"] for row in current.get("validation_failures", [])
                  if row.get("reason") == "SOURCE_FREE_HIT_DISMISSAL_CONFLICT"
                  and row.get("action") == "EXCLUDED_FROM_DERIVED_EVIDENCE_RAW_SOURCE_RETAINED"}
    if removed - exclusions.keys() or any(before[mid] != exclusions[mid] for mid in removed & exclusions.keys()):
        raise ValueError("Historical scorecards may not be removed during incremental ingestion")
    if changed:
        raise ValueError("Changed historical scorecards require a new immutable archive: " + ",".join(changed))
    return added


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True)
    parser.add_argument("--people", required=True)
    parser.add_argument("--venues", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--previous")
    args = parser.parse_args()
    result, _ = build_archive(args.archive, Path(args.people).read_bytes(), Path(args.venues).read_bytes())
    previous = json.loads(Path(args.previous).read_text()) if args.previous else None
    added = incremental_matches(previous, result) if previous else []
    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=False)
    deliveries = result.pop("deliveries")
    players = result.pop("players")
    venues = result.pop("venues")
    for name, content in (("evidence.json", result), ("players.json", players), ("venues.json", venues), ("deliveries.json", deliveries)):
        write_json(output / name, content)
    files = {name: hashlib.sha256((output / name).read_bytes()).hexdigest() for name in ("evidence.json", "players.json", "venues.json", "deliveries.json")}
    manifest = {"schema_version": "disha.bbl.manifest.v1", "status": result["status"],
                "competition": "Big Bash League", "gender": "male", "format": "T20",
                "source": result["source"], "counts": result["counts"], "seasons": result["seasons"],
                "validation_failures": result["validation_failures"], "unsupported_replay_events": result["unsupported_replay_events"],
                "incremental_added_match_ids": added, "artifact_sha256": files,
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "scientific_qualification": "NOT_CERTIFIED_BY_HISTORICAL_INGESTION"}
    write_json(output / "manifest.json", manifest)
    print(json.dumps(manifest, allow_nan=False))


if __name__ == "__main__":
    main()
