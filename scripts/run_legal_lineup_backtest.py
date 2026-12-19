"""Run a frozen historical lineup backtest from an explicit evidence document."""
import argparse
import hashlib
import json
from pathlib import Path

from gl_engine.intelligence.legal_lineup_backtest import evaluate


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--random-lineups", type=int, default=10_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--source-revision")
    args = parser.parse_args()
    raw = args.input.read_bytes()
    document = json.loads(raw)
    result = evaluate(document, random_lineups=args.random_lineups, seed=args.seed)
    result["input_sha256"] = hashlib.sha256(raw).hexdigest()
    if args.source_revision:
        result["source_revision"] = args.source_revision
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(result, stream, indent=2, allow_nan=False)
    print(json.dumps({key: value for key, value in result.items() if key != "rows"}))


if __name__ == "__main__":
    main()
