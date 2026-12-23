"""Authenticated, manifest-checksummed men's BBL observed evidence reader."""
import hashlib
import json

from botocore.exceptions import ClientError


def _digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _check(document):
    failures = document.get("validation_failures", [])
    accepted = (document.get("schema_version") == "disha.bbl.evidence.v1"
                and document.get("competition") == "Big Bash League"
                and document.get("gender") == "male" and document.get("format") == "T20"
                and document.get("counts", {}).get("wwbb_matches") == 0
                and document.get("counts", {}).get("validation_failures") == len(failures))
    if not accepted:
        raise ValueError("Invalid men's BBL evidence document")
    for failure in failures:
        if (failure.get("reason") != "SOURCE_FREE_HIT_DISMISSAL_CONFLICT"
                or failure.get("action") != "EXCLUDED_FROM_DERIVED_EVIDENCE_RAW_SOURCE_RETAINED"
                or not isinstance(failure.get("match_id"), str)
                or len(failure.get("source_sha256", "")) != 64):
            raise ValueError("Unresolved BBL evidence exclusion")
    return document


def load(s3, bucket, key):
    """Load split artifacts and bind each to the immutable manifest."""
    prefix = key.rsplit("/", 1)[0] + "/"
    manifest_raw = s3.get_object(Bucket=bucket, Key=prefix + "manifest.json")["Body"].read()
    manifest = json.loads(manifest_raw)
    expected = manifest.get("artifact_sha256", {})
    if (manifest.get("schema_version") != "disha.bbl.manifest.v1"
            or manifest.get("competition") != "Big Bash League" or manifest.get("gender") != "male"
            or manifest.get("format") != "T20" or manifest.get("counts", {}).get("wwbb_matches") != 0):
        raise ValueError("Invalid BBL evidence manifest")
    if expected.get("evidence.json") != _digest(manifest_raw) and not expected:
        raise ValueError("Missing BBL artifact checksums")
    result = {}
    for name in ("evidence.json", "players.json", "venues.json"):
        raw = s3.get_object(Bucket=bucket, Key=prefix + name)["Body"].read()
        if _digest(raw) != expected.get(name):
            raise ValueError("BBL artifact checksum mismatch: " + name)
        result[name[:-5]] = json.loads(raw)
    document = _check({**result["evidence"], "players": result["players"], "venues": result["venues"]})
    return document, _digest(manifest_raw)


def read(s3, bucket, key, *, player_id=None, venue=None, match_id=None):
    document, checksum = load(s3, bucket, key)
    base = {"schema_version": document["schema_version"], "status": document["status"],
            "competition": "Big Bash League", "gender": "male", "source": document["source"],
            "manifest_sha256": checksum}
    if player_id is not None:
        player = document["players"].get(player_id)
        if player is None:
            raise KeyError("BBL player not found")
        return {**base, "player_id": player_id, "player": player}
    if venue is not None:
        record = document["venues"].get(venue)
        if record is None:
            raise KeyError("BBL venue not found")
        return {**base, "venue": venue, "record": record}
    if match_id is not None:
        match = next((row for row in document["match_index"] if row["match_id"] == match_id), None)
        if match is None:
            raise KeyError("BBL match not found")
        return {**base, "match": match}
    return {**base, "format": "T20", "counts": document["counts"], "seasons": document["seasons"],
            "venues": [{"venue": name, "matches": row["matches"], "season_range": row["season_range"],
                        "first_innings": row["first_innings"], "second_innings": row["second_innings"],
                        "chasing_win_percentage": row["chasing_win_percentage"],
                        "pitch_condition": row["pitch_condition"], "boundary_dimensions": row["boundary_dimensions"],
                        "weather": row["weather"], "source": row["source"]} for name, row in sorted(document["venues"].items())],
            "players": [{"player_id": pid, "name": (row.get("identity") or {}).get("unique_name"),
                         "matches": row["matches"], "last_match_date": row["last_match_date"],
                         "batting": row["batting"], "bowling": row["bowling"]} for pid, row in sorted(document["players"].items())]}


def expand_retrieved_evidence(s3, bucket, key, documents, *, history_limit=20):
    """Exact-ID retrieval of source scorecard references, not extra vector documents.

    The match index contains all archived source-listed squads, unlike the player's
    truncated recent_matches summary. Bind every result to the same archive and
    manifest as the vector record, and never claim source-listed means confirmed XI.
    """
    if type(history_limit) is not int or not 1 <= history_limit <= 20:
        raise ValueError("Source history limit must be 1-20")
    evidence, manifest_sha = load(s3, bucket, key)
    archive_sha = evidence["source"]["archive_sha256"]
    matches = evidence["match_index"]
    by_player = {}
    for doc in documents:
        pid = doc["player_id"]
        if (doc["source_sha256"] != manifest_sha
                or doc.get("source_archive_sha256") != archive_sha
                or pid not in evidence["players"]):
            raise ValueError("FAISS/source evidence identity or checksum mismatch")
        by_player[pid] = []
    for match in matches:
        for team, ids in match["squads"].items():
            for pid in by_player.keys() & set(ids):
                by_player[pid].append({
                    "match_id": match["match_id"], "date": match["date"],
                    "venue": match["venue"], "team": team,
                    "opposition": [name for name in match["teams"] if name != team],
                    "source_scorecard_sha256": match["sha256"],
                    "source_url": "https://cricsheet.org/downloads/bbl_male_json.zip",
                    "squad_evidence": "SOURCE_LISTED_NOT_CONFIRMED_XI",
                })
    histories = []
    for pid, rows in by_player.items():
        row = evidence["players"][pid]
        rows.sort(key=lambda item: (item["date"], item["match_id"]), reverse=True)
        histories.append({"player_id": pid, "source_listed_matches": len(rows),
                          "match_references": rows[:history_limit],
                          "recent_observations": row.get("recent_matches", [])[-history_limit:],
                          "historical_matchups": row.get("matchups", {}),
                          "venue_splits": row.get("venue", {}),
                          "phase_splits": row.get("phase", {}),
                          "source_manifest_sha256": manifest_sha})
    dates = sorted(m["date"] for m in matches)
    return {"status": "CHECKSUM_BOUND_SOURCE_HISTORY", "competition": "Big Bash League",
            "gender": "male", "format": "T20", "source_manifest_sha256": manifest_sha,
            "source_archive_sha256": archive_sha,
            "coverage": {"archive_players": len(evidence["players"]),
                         "archive_matches": len(matches), "archive_venues": len(evidence["venues"]),
                         "first_match_date": dates[0] if dates else None,
                         "last_match_date": dates[-1] if dates else None,
                         "scope": "Archived men's BBL only; not a current or all-league corpus",
                         "match_references_per_player_limit": history_limit},
            "players": histories}
