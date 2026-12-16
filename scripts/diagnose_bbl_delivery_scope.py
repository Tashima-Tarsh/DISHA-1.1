"""Diagnose BBL delivery cohort filtering without changing eligibility."""
import argparse
from collections import Counter
import json
from pathlib import Path

from gl_engine.intelligence.delivery import _documents, _eligible


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("output")
    args = parser.parse_args()
    counts = Counter()
    samples = []
    for match_id, raw in _documents(args.source):
        document = json.loads(raw)
        info = document["info"]
        if max(info["dates"]) < "2025-12-01":
            continue
        accepted = _eligible(info, "male", "T20")
        counts[accepted] += 1
        samples.append({"match_id": match_id, "date": max(info["dates"]), "eligible": accepted,
                        "match_type": info.get("match_type"), "gender": info.get("gender"),
                        "overs": info.get("overs"), "balls_per_over": info.get("balls_per_over"),
                        "outcome": info.get("outcome"), "innings": len(document.get("innings", []))})
    result = {"counts": dict(counts), "matches": samples}
    Path(args.output).open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"counts": dict(counts), "samples": samples[:4]}, indent=2))


if __name__ == "__main__":
    main()
