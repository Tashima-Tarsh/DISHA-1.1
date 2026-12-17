"""Evaluate full-match ILT20/ODI on archived fixtures with frozen models."""
import argparse
from datetime import date
import hashlib
import json
from pathlib import Path
import numpy as np

from gl_engine.intelligence.delivery import load_model, _documents, _eligible
from gl_engine.intelligence.evidence import load_evidence
from gl_engine.intelligence.full_match_research import evaluate_fixture, observed_result
from gl_engine.intelligence.phase_adjustment import PhaseAdjustedDelivery


def evaluate(source, model_dir, phase, *, start, end, match_format, competition, gender="male", n_sims=16, limit=20, seed=42):
    phase_record = json.loads(Path(phase).read_bytes())[match_format]
    model_path = Path(model_dir) / "male.json" if match_format == "T20" else Path(model_dir) / "male-ODI.json"
    evidence_path = Path(model_dir) / "male-evidence.json" if match_format == "T20" else Path(model_dir) / "male-ODI-evidence.json"
    model = load_model(model_path)
    evidence = load_evidence(evidence_path)
    adjusted = PhaseAdjustedDelivery(model, artifact=phase, model_path=model_path,
                                     gender=gender, competition=competition, fixture_date=date(2026, 12, 17))
    rows = []
    excluded = []
    filter_counts = {"documents": 0, "eligible": 0, "competition_mismatch": 0, "date_mismatch": 0, "format_mismatch": 0}
    if Path(source).is_dir():
        documents = [(path.stem, path.read_bytes()) for path in sorted(Path(source).glob("*.json"))]
    else:
        documents = _documents(source)
    competition_aliases = {"ILT20": {"ILT20", "International League T20"},
                           "BBL": {"BBL", "Big Bash League"},
                           "ODI": {"ODI", "One-Day International"}}
    allowed_competitions = competition_aliases.get(competition, {competition})
    if match_format == "ODI":
        raise ValueError("ODI full-match evaluation is blocked: source archive is 50 overs, current ODI simulator/model supports only 45 overs")
    for match_id, raw in documents:
        document = json.loads(raw)
        info = document["info"]
        filter_counts["documents"] += 1
        day = max(info["dates"])
        if not _eligible(info, gender, match_format):
            filter_counts["format_mismatch"] += 1
            continue
        if day < start or day >= end:
            filter_counts["date_mismatch"] += 1
            continue
        if competition == "ODI":
            if info.get("team_type") != "international":
                filter_counts["competition_mismatch"] += 1
                continue
        elif competition and info.get("event", {}).get("name") not in allowed_competitions:
            filter_counts["competition_mismatch"] += 1
            continue
        filter_counts["eligible"] += 1
        try:
            observed = observed_result(document, match_id)
            original = evaluate_fixture(document, model=model, identity_evidence=evidence, n_sims=n_sims, seed=seed)
            adjusted_result = evaluate_fixture(document, model=adjusted, identity_evidence=evidence, n_sims=n_sims, seed=seed)
            rows.append({"match_id": match_id, "observed": observed,
                         "original": original["prediction"], "adjusted": adjusted_result["prediction"]})
        except (ValueError, RuntimeError) as exc:
            excluded.append({"match_id": match_id, "reason": str(exc)})
        if len(rows) >= limit:
            break
    if not rows:
        raise ValueError("No eligible full-match fixtures; filters=" + json.dumps(filter_counts) + "; exclusions=" + json.dumps(excluded))
    def errors(key, variant):
        total_a, total_b, wicket_a, wicket_b = [], [], [], []
        for row in rows:
            actual = row["observed"]
            predicted = row[variant]
            total_a.append(predicted["team_totals"]["A"]["mean"] - actual["team_totals"]["A"])
            total_b.append(predicted["team_totals"]["B"]["mean"] - actual["team_totals"]["B"])
            wicket_a.append(predicted["wickets"]["A"]["mean"] - actual["wickets"]["A"])
            wicket_b.append(predicted["wickets"]["B"]["mean"] - actual["wickets"]["B"])
        def summary(values):
            values = np.asarray(values)
            return {"mae": float(np.abs(values).mean()), "rmse": float(np.sqrt(np.square(values).mean())), "bias": float(values.mean())}
        return {"team_total_A": summary(total_a), "team_total_B": summary(total_b),
                "wickets_A": summary(wicket_a), "wickets_B": summary(wicket_b)}
    empirical = [row["observed"] for row in rows]
    actual_totals = np.asarray([v for row in empirical for v in (row["team_totals"]["A"], row["team_totals"]["B"])])
    actual_wickets = np.asarray([v for row in empirical for v in (row["wickets"]["A"], row["wickets"]["B"])])
    baseline = {"team_total_mae": float(np.abs(actual_totals - actual_totals.mean()).mean()),
                "team_total_rmse": float(np.sqrt(np.square(actual_totals - actual_totals.mean()).mean())),
                "wickets_mae": float(np.abs(actual_wickets - actual_wickets.mean()).mean()),
                "wickets_rmse": float(np.sqrt(np.square(actual_wickets - actual_wickets.mean()).mean()))}
    result = {"status": "RETROSPECTIVE_FULL_MATCH_RESEARCH_NOT_INDEPENDENT",
              "cohort": {"start": start, "end": end, "format": match_format, "gender": gender, "competition": competition},
              "matches": len(rows), "simulations_per_match": n_sims, "seed": seed,
              "filter_counts": filter_counts,
              "empirical_mean_baseline": baseline, "original": errors("original", "original"),
              "adjusted": errors("adjusted", "adjusted"), "excluded": excluded,
              "phase_model_sha256": phase_record["model_sha256"], "promotion": False,
              "source_archive_sha256": hashlib.sha256(Path(source).read_bytes()).hexdigest() if Path(source).is_file() else None}
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--phase", required=True)
    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)
    parser.add_argument("--format", required=True, choices=["T20", "ODI"])
    parser.add_argument("--competition", required=True)
    parser.add_argument("--gender", default="male")
    parser.add_argument("--simulations", type=int, default=16)
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    result = evaluate(args.source, args.model_dir, args.phase, start=args.start, end=args.end,
                      match_format=args.format, competition=args.competition, gender=args.gender,
                      n_sims=args.simulations, limit=args.limit, seed=args.seed)
    Path(args.output).open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
