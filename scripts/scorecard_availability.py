"""Measure Cricsheet publication availability for scientific partitions.

This is a read-only diagnostic: same-day/later scorecards are never made eligible
for pre-match research by changing their creation timestamp.
"""
import argparse
from collections import Counter
import json
from pathlib import Path


def availability_partition(day, *, calibration="2025-01-01", development="2026-01-01"):
    if day < calibration:
        return "CALIBRATION"
    if day < development:
        return "DEVELOPMENT"
    return "CONFIRMATION"


def scorecard_availability(paths):
    counts = Counter()
    rows = []
    for path in paths:
        document = json.loads(Path(path).read_bytes())
        info = document.get("info", {})
        dates = info.get("dates")
        if not dates:
            counts["MISSING_MATCH_DATE"] += 1
            continue
        day = max(dates)
        created = document.get("meta", {}).get("created")
        partition = availability_partition(day)
        available = bool(created and created < day)
        counts[(partition, available)] += 1
        rows.append({"match_id": Path(path).stem, "date": day, "created": created,
                     "partition": partition, "available_prematch": available})
    return {"counts": {partition + ":" + str(available): count
                       for (partition, available), count in sorted(counts.items())},
            "matches": rows, "same_day_or_later_creation_excluded": True}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    paths = sorted(args.archive.glob("*.json")) if args.archive.is_dir() else []
    if not paths:
        raise ValueError("Cricsheet JSON directory required")
    result = scorecard_availability(paths)
    args.output.open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["counts"], indent=2))


if __name__ == "__main__":
    main()
