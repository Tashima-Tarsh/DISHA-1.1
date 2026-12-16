"""Compute observed-vs-simulated full-match errors from retained evidence."""
import argparse
import json
from pathlib import Path
import numpy as np


def summarize_errors(values):
    values = np.asarray(values, dtype=float)
    if not values.size or not np.isfinite(values).all():
        raise ValueError("Finite error observations required")
    return {"observations": len(values), "mean_error": float(values.mean()),
            "mae": float(np.abs(values).mean()), "rmse": float(np.sqrt(np.square(values).mean()))}


def diagnostics(document):
    if document.get("schema_version") != "disha.bbl.full-match-validation.v1":
        raise ValueError("Unsupported full-match evidence")
    result = {"totals": {}, "wickets": {}, "fantasy_bias": {},
              "scope": "RETAINED_DEVELOPMENT_DIAGNOSTIC_NOT_CONFIRMATION_OR_PROMOTION"}
    for side in ("A", "B"):
        totals = [float(np.mean(row["team_totals"][side])) - row["actual_totals"][side]
                  for row in document["analyses"]]
        result["totals"][side] = summarize_errors(totals)
        result["totals"][side]["trajectory_distribution"] = summarize_errors([
            total - row["actual_totals"][side]
            for row in document["analyses"] for total in row["team_totals"][side]])
        result["wickets"][side] = summarize_errors([
            value - row["actual_wickets"][side]
            for row in document["analyses"] for value in row["wickets"][side]])
    result["fantasy_bias"] = summarize_errors([
        error for row in document["analyses"] for error in row["errors"]])
    result["matches"] = len(document["analyses"])
    result["official_fantasy_ground_truth"] = False
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    args = parser.parse_args()
    result = diagnostics(json.loads(Path(args.input).read_bytes()))
    Path(args.output).open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
