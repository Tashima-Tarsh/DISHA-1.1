"""Build a legal-backtest evidence document for ILT20 fixture 1557465.

Roles/credits come from the retained user-provided DREM table. Outcomes come
from the official Cricsheet archive. The pre-match pool is not independently
verified, so the output is development evidence only.
"""
import argparse
import csv
import json
import zipfile
from pathlib import Path

from gl_engine.complete_events import empty_player, scorecard_fantasy
from gl_engine.historical_replay import replay_match

ALIASES = {
    "PD Salt": "dc_phil_salt", "F du Plessis": "dc_faf_du_plessis",
    "Sediqullah Atal": "dc_sediqullah_atal", "MP Stoinis": "dc_marcus_stoinis",
    "SW Billings": "dc_sam_billings", "R Powell": "dc_rovman_powell",
    "Hassan Khan": "dc_hassan_khan", "TJ Moores": "dc_tom_moores",
    "MR Adair": "dc_mark_adair", "Muhammad Arfan": "dc_muhammad_arfan",
    "Noor Ahmad": "dc_noor_ahmad", "Zuhaib Zubair": "dc_zuhaib_zubair",
    "TL Seifert": "sw_tim_seifert", "PI Walter": "sw_paul_walter",
    "JM Vince": "sw_james_vince", "T Banton": "sw_tom_banton",
    "Sikandar Raza": "sw_sikandar_raza", "GF Linde": "sw_george_linde",
    "Mohammad Nabi": "sw_mohammad_nabi", "LV van Beek": "sw_logan_van_beek",
    "Luqman Faisal": "sw_luqman_faisal", "AU Rashid": "sw_adil_rashid",
    "Farhan Khan": "sw_farhan_khan", "Waqar Salamkheil": "sw_waqar_salamkheil",
}


def official_participants(document):
    """Return official named participants and validate replacement evidence."""
    participants = {}
    info = document["info"]
    for team, names in info["players"].items():
        if len(names) != len(set(names)):
            raise ValueError("Duplicate official player")
        for name in names:
            participants[name] = team
    for innings in document.get("innings", []):
        for over in innings.get("overs", []):
            for delivery in over.get("deliveries", []):
                for change in delivery.get("replacements", {}).get("match", []):
                    team = change.get("team")
                    if team not in info["players"]:
                        raise ValueError("Replacement team missing from official players")
                    for key in ("in", "out"):
                        name = change.get(key)
                        if name not in info["players"][team]:
                            raise ValueError("Replacement player missing from official players")
                        participants[name] = team
    return participants


def build(archive, players_path, research_path, scoring_path):
    with zipfile.ZipFile(archive) as z:
        document = json.loads(z.read("1557465.json"))
    with open(players_path, newline="", encoding="utf-8") as stream:
        player_rows = {row["player_id"]: row for row in csv.DictReader(stream)}
    research = json.loads(Path(research_path).read_text())
    scoring = json.loads(Path(scoring_path).read_text())
    replay = replay_match(document)
    assert not replay["unsupported_events"], replay["unsupported_events"]
    participants = official_participants(document)
    ids = {}
    roles = {}
    for name, team in participants.items():
        pid = ALIASES[name]
        assert pid not in ids.values(), pid
        ids[name] = pid
        row = player_rows[pid]
        assert row["full_name"] in research[pid]["verified_identity"] or research[pid]["verified_identity"] in row["full_name"]
        roles[name] = row["role"]
    cricket_ids = {name: document["info"]["registry"]["people"][name] for name in ids}
    scoring_roles = {cricket_ids[name]: roles[name] for name in ids}
    scoring_participation = {cricket_ids[name]: True for name in ids}
    card = {pid: replay["players"].get(pid, empty_player()) for pid in cricket_ids.values()}
    scored = scorecard_fantasy(card, participation=scoring_participation, roles=scoring_roles)
    assert scored["rule_version"].startswith("dream11")
    assert set(scored["player_points"]) == set(scoring_participation)
    actual = {ids[name]: scored["player_points"][cricket_ids[name]] for name in ids}
    pool = []
    predicted = {}
    for team in document["info"]["teams"]:
        for name in document["info"]["players"][team]:
            pid = ids[name]
            row = player_rows[pid]
            player_research = research[pid]
            mean = float(player_research["expected_fantasy_points"])
            predicted[pid] = {"mean": mean, "p10": mean, "p50": mean, "p90": mean}
            pool.append({"id": pid, "role": row["role"], "credits": float(row["credits"]),
                         "side": "A" if team == "Dubai Capitals" else "B",
                         "source": "User-provided DREM transcription in data/research/dc_vs_sw/players.csv"})
    rules = scoring["team_constraints"]
    constraints = {
        "credit_budget": rules["credit_budget"],
        "max_per_side": rules["max_from_one_team"],
        "role_limits": {
            "WK": [rules["min_wicketkeepers"], rules["max_wicketkeepers"]],
            "BAT": [rules["min_batters"], rules["max_batters"]],
            "AR": [rules["min_all_rounders"], rules["max_all_rounders"]],
            "BOWL": [rules["min_bowlers"], rules["max_bowlers"]],
        },
        "captain_multiplier": scoring["scoring"]["multipliers"]["captain"],
        "vice_multiplier": scoring["scoring"]["multipliers"]["vice_captain"],
        "source": scoring["source_url"] + " (user-provided transcription)",
    }
    reference_ids = {p["id"] for ref in json.loads(Path("data/research/dc_vs_sw/research_lineups.json").read_text()).values() for p in ref["lineup"]}
    return {
        "schema_version": "disha.ilt20.retrospective-reference.v1",
        "limitations": [
            "24 named players reconstructed from official Cricsheet; not a recovered pre-match platform pool.",
            "Roles/credits and expected points are user-provided DREM transcription, not independent platform evidence.",
            "Prediction is mean-only with flat quantiles; not a calibrated joint model and not trained on AWS in this step.",
            "Retrospective reference only: no independently verified forecast cutoff or contest rules; not a legal-lineup backtest input.",
            "Actual points are reconstructed using the current scoring engine; platform-awarded points are unavailable.",
            "User research lineups contain players outside this match-day pool and are not scored as legal entries.",
        ],
        "matches": [{
            "match_id": "1557465", "match_start_utc": "2026-12-08T14:30:00Z",
            "prediction_frozen_at": None,  # No verified frozen forecast timestamp recovered.
            "prediction_source": "User-provided DREM expected_fantasy_points; flat quantiles only",
            "actual_points_source": "Official Cricsheet 1557465 reconstruction; not platform-awarded points",
            "scoring_rule_version": scored["rule_version"],
            "contest_rules_verified": False, "pre_match_pool_verified": False,
            "platform_points_verified": False,
            "pool": pool, "rules": constraints,
            "predicted_points": predicted, "actual_points": actual,
        }],
        "reference_lineups_excluded": sorted(reference_ids - set(ids.values())),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--players", required=True, type=Path)
    parser.add_argument("--research", required=True, type=Path)
    parser.add_argument("--scoring", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = build(args.archive, args.players, args.research, args.scoring)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False))
    print(json.dumps({"players": len(result["matches"][0]["pool"]),
                      "reference_lineups_excluded": result["reference_lineups_excluded"],
                      "limitations": result["limitations"]}))


if __name__ == "__main__":
    main()
