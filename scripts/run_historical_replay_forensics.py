"""Run source-bound historical forecast forensics on explicitly mapped fixtures.

No training, tuning or model promotion. Inputs are immutable archived forecast
and result documents. Only explicitly joined actual points produce point MAE;
missing projections remain missing.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
from pathlib import Path

from gl_engine.intelligence.replay_forensics import perfect_cvc, rank_overlap, summarize_errors


def read(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def evaluate_hur_sta(pre: dict, post: dict) -> dict:
    projections = {row["name"]: row for row in pre["aws_player_projections_400sims"]}
    actual = {row["name"]: row for row in post["actual_players_final_ownership"]}
    names = sorted(set(projections) & set(actual))
    rows = [{"player": name, "role": actual[name]["role"],
             "predicted": projections[name]["mean"], "actual": actual[name]["pts"]}
            for name in names]
    winner = post["top_leaderboard_mega49"][0]
    teams = []
    for team in post["user_locked_teams"]:
        cvc = perfect_cvc(team["players"], {name: row["pts"] for name, row in actual.items()}, team["pts"])
        teams.append({"team": team["team"], **cvc,
                      "rank1_gap": winner["pts"] - team["pts"],
                      "rank1_overlap": rank_overlap(team["players"], winner["players"]),
                      "captain_match": team["c"] == winner["c"],
                      "vice_captain_match": team["vc"] == winner["vc"]})
    role_metrics = {}
    for role in ("BAT", "AR", "BOWL", "WK"):
        selected = [row for row in rows if row["role"] == role]
        errors = [row["predicted"] - row["actual"] for row in selected]
        role_metrics[role] = {"players": len(selected),
                              "mae": sum(abs(value) for value in errors) / len(errors),
                              "bias": sum(errors) / len(errors)}
    return {"match_id": post["match_id"], "cricbuzz_match_id": post["cricbuzz_match_id"],
            "forecast_provenance": pre["aws_provenance"], "metrics": summarize_errors(rows),
            "by_role": role_metrics, "teams": teams, "player_errors": rows,
            "point_source": "ARCHIVED_PLATFORM_REPORTED"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-directory", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    prefix = "gl_research__actual_contest_calibration__"
    pre = read(args.source_directory / (prefix + "prelock-2026-12-29-hur-vs-sta-final-v2.json"))
    post = read(args.source_directory / (prefix + "postmatch-2026-12-29-hur-vs-sta.json"))
    report = evaluate_hur_sta(pre, post)
    report.update({
        "schema": "disha.historical-replay.forensics-runner.v1",
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "source_sha256": {
            "forecast": hashlib.sha256((args.source_directory / (prefix + "prelock-2026-12-29-hur-vs-sta-final-v2.json")).read_bytes()).hexdigest(),
            "result": hashlib.sha256((args.source_directory / (prefix + "postmatch-2026-12-29-hur-vs-sta.json")).read_bytes()).hexdigest(),
        },
        "limitations": [
            "Single-fixture diagnostic, not an independent holdout or future certification.",
            "Perfect-information C/VC values are diagnostic upper bounds only.",
            "Archived platform-reported points are not independently reconstructed here.",
        ],
        "model_promotion": False,
    })
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({"match_id": report["match_id"], "metrics": report["metrics"],
                      "output": str(args.output),
                      "sha256": hashlib.sha256(args.output.read_bytes()).hexdigest()}, indent=2))


if __name__ == "__main__":
    main()
