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
