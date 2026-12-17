"""Measure ODI source overs allocations before choosing compatible fixtures."""
import argparse
from collections import Counter
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    args = parser.parse_args()
    counts = Counter()
    examples = []
    for path in Path(args.source).glob("*.json"):
        document = json.loads(path.read_bytes())
        info = document["info"]
        counts[info.get("overs")] += 1
        if info.get("overs") == 45 and len(examples) < 10:
            examples.append({"match_id": path.stem, "dates": info.get("dates"), "event": info.get("event")})
    print(json.dumps({"overs_counts": counts, "45_over_examples": examples}, indent=2))


if __name__ == "__main__":
    main()
