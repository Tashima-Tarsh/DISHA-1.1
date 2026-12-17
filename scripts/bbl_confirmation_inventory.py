"""Inventory post-freeze BBL evidence without tuning on final holdout."""
import argparse
from collections import Counter
import json
from pathlib import Path
import zipfile


def eligible(document, *, freeze="2025-12-01"):
    info = document["info"]
    day = max(info["dates"])
    if day < freeze:
        return False, "PRE_FREEZE"
    if info.get("event", {}).get("name") != "Big Bash League" or info.get("gender") != "male" or info.get("match_type") != "T20":
        return False, "WRONG_COHORT"
    if info.get("outcome", {}).get("method"):
        return False, "ADJUSTED_RESULT"
    if info.get("outcome", {}).get("result") == "no result":
        return False, "NO_RESULT"
    squads = info.get("players", {})
    if len(squads) != 2 or any(len(squad) != 11 for squad in squads.values()):
        return False, "SOURCE_SQUAD_NOT_TWO_ELEVENS"
    if not info.get("registry", {}).get("people"):
        return False, "MISSING_CANONICAL_REGISTRY"
    return True, "ELIGIBLE"


def inventory(source):
    path = Path(source)
    rows = []
    if path.is_dir():
        documents = [(p.stem, json.loads(p.read_bytes())) for p in sorted(path.glob("*.json"))]
    else:
        with zipfile.ZipFile(path) as archive:
            documents = [(Path(name).stem, json.loads(archive.read(name)))
                         for name in sorted(archive.namelist()) if name.endswith(".json")]
    for match_id, document in documents:
        accepted, reason = eligible(document)
        row={"match_id": match_id, "date": max(document["info"]["dates"]),
             "eligible": accepted, "reason": reason,
             "squad_sizes": {team: len(players) for team, players in document["info"].get("players", {}).items()}}
        if reason=="SOURCE_SQUAD_NOT_TWO_ELEVENS":
            from gl_engine.intelligence.bbl_replacement_replay import observed_rosters
            try:
                row["replacement_replay"]=observed_rosters(document)
            except ValueError as exc:
                row["replacement_replay"]={"status":"UNSUPPORTED","reason":str(exc)}
        rows.append(row)
    return {"counts": dict(Counter(row["reason"] for row in rows)),
            "eligible_count": sum(row["eligible"] for row in rows),
            "replacement_replay_count": sum(row.get("replacement_replay",{}).get("status")=="OBSERVED_REPLACEMENT_ROSTER_REPLAY_ONLY" for row in rows), "matches": rows,
            "confirmation_used_for_selection": None,
            "confirmation_overlap_checked": False,
            "availability_verified": False,
            "status": "ELIGIBILITY_ONLY_NOT_PREDICTION_OR_CERTIFICATION"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("source")
    parser.add_argument("output")
    args = parser.parse_args()
    result = inventory(args.source)
    Path(args.output).open("x").write(json.dumps(result, indent=2) + "\n")
    print(json.dumps({key: value for key, value in result.items() if key != "matches"}, indent=2))


if __name__ == "__main__":
    main()
