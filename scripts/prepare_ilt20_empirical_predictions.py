"""Fit pre-match empirical ILT20 player-point distributions on prior scorecards.

No future match evidence is used. Current roles are used as a fixed-role
retrospective approximation because historical platform role snapshots are not
available. Output is a development baseline, not a calibrated joint model.
"""
import argparse
import hashlib
import json
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from gl_engine.complete_events import empty_player, scorecard_fantasy
from gl_engine.historical_replay import replay_match
from scripts.prepare_ilt20_legal_backtest import ALIASES, official_participants


def observed_names(document):
    names = set()
    for innings in document["innings"]:
        for over in innings["overs"]:
            for delivery in over["deliveries"]:
                for key in ("batter", "bowler", "non_striker"):
                    if key in delivery:
                        names.add(delivery[key])
                for wicket in delivery.get("wickets", []):
                    if "player_out" in wicket:
                        names.add(wicket["player_out"])
                    for fielder in wicket.get("fielders", []):
                        if "name" in fielder:
                            names.add(fielder["name"])
    return names


def availability(match, cutoff):
    info = match.get("info", {})
    if max(info.get("dates", ["9999-12-31"])) >= cutoff:
        return "after_match_date"
    created = match.get("meta", {}).get("created")
    if isinstance(created, str) and created[:10] >= cutoff:
        return "after_created"
    return None


def build(document, archive_path, cutoff, min_player_matches=3):
    match = document["matches"][0]
    match_date = match["match_start_utc"][:10]
    freeze_date = match["prediction_frozen_at"][:10]
    date.fromisoformat(match_date)
    date.fromisoformat(freeze_date)
    if cutoff > match_date:
        raise ValueError("Cutoff cannot follow match date")
    if cutoff > freeze_date:
        raise ValueError("Cutoff cannot follow prediction freeze")
    pool = match["pool"]
    local_roles = {p["id"]: p["role"] for p in pool}
    local_to_name = {local: name for name, local in ALIASES.items()}
    target_roles = {local: role for local, role in local_roles.items()}
    by_player = defaultdict(list)
    by_role = defaultdict(list)
    used = []
    excluded = []
    future_metadata_excluded = 0
    with zipfile.ZipFile(archive_path) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            match = json.loads(archive.read(name))
            info = match.get("info", {})
            if info.get("event", {}).get("name") != "International League T20":
                continue
            availability_status = availability(match, cutoff)
            if availability_status == "after_match_date":
                continue
            if availability_status == "after_created":
                future_metadata_excluded += 1
                continue
            try:
                replay = replay_match(match)
                if replay["unsupported_events"] or len(replay["innings"]) != 2:
                    raise ValueError("Unsupported match evidence")
                registry = info["registry"]["people"]
                roles = {}
                participation = {}
                target_cids = {}
                for player_name, team in official_participants(match).items():
                    cid = registry[player_name]
                    roles[cid] = "BAT"
                    participation[cid] = True
                    if player_name in ALIASES:
                        local = ALIASES[player_name]
                        if local in target_roles:
                            target_cids[cid] = local
                            roles[cid] = target_roles[local]
                scored = scorecard_fantasy(replay["players"], participation=participation, roles=roles)
                for cid, local in target_cids.items():
                    if cid in scored["player_points"]:
                        value = float(scored["player_points"][cid])
                        by_player[local].append(value)
                        by_role[target_roles[local]].append(value)
                used.append(name[:-5])
            except (KeyError, TypeError, ValueError) as exc:
                excluded.append({"match_id": name[:-5], "reason": str(exc)})
    if not used:
        raise ValueError("No prior ILT20 matches available")
    global_values = [value for values in by_role.values() for value in values]
    if not global_values:
        raise ValueError("No target-player historical points available")
    predictions = {}
    counts = {}
    for local, role in target_roles.items():
        values = by_player[local]
        source = "player"
        if len(values) < min_player_matches:
            values = by_role[role]
            source = "role_pool"
        if len(values) < min_player_matches:
            values = global_values
            source = "global_pool"
        arr = np.asarray(values, dtype=float)
        predictions[local] = {
            "mean": float(arr.mean()), "p10": float(np.quantile(arr, .1)),
            "p50": float(np.quantile(arr, .5)), "p90": float(np.quantile(arr, .9)),
        }
        counts[local] = {"observations": len(values), "source": source}
    document["matches"][0]["predicted_points"] = predictions
    document["matches"][0]["prediction_source"] = (
        f"Empirical ILT20 point distributions from {len(used)} pre-{cutoff} official scorecards; "
        "current roles as fixed-role retrospective approximation; not calibrated or joint"
    )
    document["empirical_baseline"] = {
        "cutoff": cutoff, "matches_used": len(used), "excluded_matches": len(excluded),
        "future_metadata_excluded": future_metadata_excluded,
        "archive_sha256": hashlib.sha256(Path(archive_path).read_bytes()).hexdigest(),
        "excluded": excluded[:50], "min_player_matches": min_player_matches,
        "player_observation_counts": counts,
        "independent_confirmation": False, "future_data_used": False,
        "limitations": "Fixed current roles, no venue/weather/opponent features, not a calibrated joint model",
    }
    return document


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--cutoff", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    date.fromisoformat(args.cutoff)
    document = json.loads(args.input.read_text())
    result = build(document, args.archive, args.cutoff)
    args.output.write_text(json.dumps(result, indent=2, allow_nan=False))
    print(json.dumps({"cutoff": args.cutoff, "matches_used": result["empirical_baseline"]["matches_used"],
                      "excluded_matches": result["empirical_baseline"]["excluded_matches"]}))


if __name__ == "__main__":
    main()
