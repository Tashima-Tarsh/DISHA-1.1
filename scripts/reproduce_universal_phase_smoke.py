"""Reproduce PR161 paired smoke using the supported fixture pipeline.

Retrospective development only; no independent validation or model promotion.
"""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import numpy as np

from gl_engine.intelligence.pipeline import Fixture, Identity, analyze_fixture
from gl_engine.intelligence.evidence import load_evidence


def run_smoke(*, fixture, model_dir, phase_path, output, gender, match_format, competition, simulations=32, seed=42):
    document = json.loads(Path(fixture).read_bytes())
    phase = json.loads(Path(phase_path).read_bytes())
    record = phase[match_format]
    model_path = Path(model_dir) / "male.json"
    if not model_path.exists():
        model_path = Path(model_dir) / "male-ODI.json"
    if hashlib.sha256(model_path.read_bytes()).hexdigest() != record["model_sha256"]:
        raise ValueError("Model binding differs from phase diagnostic")
    info = document["info"]
    teams = info["teams"]
    toss = info.get("toss", {})
    if match_format == "T20" and Path(fixture).stem == "1346949":
        batting_first = teams[0]  # Original PR161 archived-roster assignment.
    elif toss.get("decision") == "bat":
        batting_first = toss.get("winner")
    else:
        batting_first = teams[1] if toss.get("winner") == teams[0] else teams[0]
    batting_second = teams[1] if batting_first == teams[0] else teams[0]
    squad = info["players"]
    evidence = load_evidence(Path(model_dir) / ("male-evidence.json" if match_format == "T20" else "male-ODI-evidence.json"))
    registry = info["registry"]["people"]
    resolved_a = [evidence.resolve(name, registry.get(name)) for name in squad[batting_first]]
    resolved_b = [evidence.resolve(name, registry.get(name)) for name in squad[batting_second]]
    fixture_input = Fixture(match_id=Path(fixture).stem, match_date=date(2026, 12, 17), gender=gender,
                            format=match_format, venue=info.get("venue"), source="retrospective-pr161-smoke",
                            team_a=[Identity(id=row["id"], name=row["name"]) for row in resolved_a],
                            team_b=[Identity(id=row["id"], name=row["name"]) for row in resolved_b],
                            xi_confirmed=True, batting_first_confirmed=True)
    summary = {"status": "RETROSPECTIVE_SMOKE_NOT_INDEPENDENT", "match_id": Path(fixture).stem,
               "match_format": match_format, "simulations": simulations, "seed": seed,
               "model_sha256": record["model_sha256"], "model_scope": record["model_as_of"], "variants": {}}
    for label, phase_artifact in (("ORIGINAL", None), ("ADJUSTED", phase_path)):
        result = analyze_fixture(fixture_input, directory=model_dir, n_sims=simulations, seed=seed,
                                 phase_artifact=phase_artifact, competition=competition,
                                 include_samples=True, persist=False, audit_ledgers=True)
        summary["variants"][label] = {
            "team_totals_median": {side: float(np.median(values)) for side, values in result["team_totals"].items()},
            "team_totals_mean": {side: float(np.mean(values)) for side, values in result["team_totals"].items()},
            "wickets_median": {side: float(np.median(values)) for side, values in result["wickets"].items()},
            "audited_innings": result["audited_innings"],
            "report_status": result.get("report_status")}
    Path(output).open("x").write(json.dumps(summary, indent=2) + "\n")
    return summary


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--phase", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--gender", default="male")
    parser.add_argument("--format", required=True, choices=["T20", "ODI"])
    parser.add_argument("--competition", required=True)
    parser.add_argument("--simulations", type=int, default=32)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    print(json.dumps(run_smoke(fixture=args.fixture, model_dir=args.model_dir, phase_path=args.phase,
                               output=args.output, gender=args.gender, match_format=args.format,
                               competition=args.competition, simulations=args.simulations, seed=args.seed), indent=2))


if __name__ == "__main__":
    main()
