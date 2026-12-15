import json
import zipfile

import pytest

from gl_engine.intelligence.bbl_archive import build_archive, delivery_facts, process_match
from gl_engine.intelligence.bbl_ingest import incremental_matches
from gl_engine.intelligence.bbl_research import read


def scorecard(gender="male", competition="Big Bash League"):
    return {"meta": {"created": "2024-01-01"}, "info": {
        "event": {"name": competition}, "gender": gender, "match_type": "T20", "dates": ["2024-01-01"],
        "season": "2023/24", "venue": "Test Oval", "city": "Test City", "teams": ["A", "B"],
        "players": {"A": ["a", "b"], "B": ["c", "d"]},
        "registry": {"people": {"a": "a", "b": "b", "c": "c", "d": "d"}, "venues": {"Test Oval": "v"}},
        "toss": {"winner": "A", "decision": "bat"}, "outcome": {"winner": "A"}},
        "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [
            {"batter": "a", "non_striker": "b", "bowler": "c", "runs": {"batter": 4, "extras": 0, "total": 4}},
            {"batter": "a", "non_striker": "b", "bowler": "c", "runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"wides": 1}},
            {"batter": "a", "non_striker": "b", "bowler": "c", "runs": {"batter": 0, "extras": 0, "total": 0},
             "wickets": [{"kind": "caught and bowled", "player_out": "a"}]},
        ]}]}]}


def test_delivery_total_reconciliation_preserves_nonlegal_ball():
    row = {"runs": {"batter": 1, "extras": 2, "total": 3}, "extras": {"noballs": 1, "byes": 1}}
    _, extras, legal, conceded = delivery_facts(row)
    assert legal is False and conceded == 2
    with pytest.raises(ValueError, match="Delivery total"):
        delivery_facts({"runs": {"batter": 1, "extras": 0, "total": 3}})


def test_scope_rejects_wwbl_and_other_competitions():
    with pytest.raises(ValueError, match="men's Big Bash"):
        process_match("w", json.dumps(scorecard(gender="female")).encode())
    with pytest.raises(ValueError, match="men's Big Bash"):
        process_match("i", json.dumps(scorecard(competition="Indian Premier League")).encode())


def test_archive_counts_identity_and_caught_bowled(tmp_path):
    path = tmp_path / "bbl.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("m1.json", json.dumps(scorecard()))
    people = b"identifier,name,unique_name,key_cricinfo\na,A,A,1\nb,B,B,2\nc,C,C,3\nd,D,D,4\n"
    venues = b"identifier,name,unique_name,key_cricinfo\nv,Test Oval,Test Oval,10\n"
    result, warehouse = build_archive(path, people, venues)
    assert result["counts"]["matches"] == 1
    assert result["counts"]["all_deliveries"] == 3
    assert result["counts"]["legal_deliveries"] == 2
    assert result["counts"]["wwbb_matches"] == 0
    assert result["players"]["c"]["fielding"]["catches"] == 1
    assert result["players"]["c"]["bowling"]["legal_balls"] == 2
    assert result["players"]["c"]["batting"]["balls_faced"] == 0
    assert result["players"]["a"]["batting"]["runs"] == 4
    assert result["players"]["a"]["bowling"]["legal_balls"] == 0
    assert result["venues"]["Test Oval"]["phases"]["POWERPLAY"]["deliveries"] == 3
    assert result["venues"]["Test Oval"]["first_innings"]["mean"] == 5
    assert len(warehouse.matches) == 1


def test_incremental_updates_reject_mutated_or_deleted_history():
    previous = {"match_index": [{"match_id": "m", "sha256": "a"}]}
    current = {"match_index": [{"match_id": "m", "sha256": "a"}, {"match_id": "n", "sha256": "b"}]}
    assert incremental_matches(previous, current) == ["n"]
    with pytest.raises(ValueError, match="Changed historical"):
        incremental_matches(previous, {"match_index": [{"match_id": "m", "sha256": "changed"}]})
    with pytest.raises(ValueError, match="may not be removed"):
        incremental_matches(previous, {"match_index": []})


class FakeS3:
    def __init__(self, objects): self.objects = objects
    def get_object(self, *, Bucket, Key):
        from io import BytesIO
        return {"Body": BytesIO(self.objects[Key])}


def split_bundle():
    import hashlib
    evidence = {"schema_version": "disha.bbl.evidence.v1", "competition": "Big Bash League", "gender": "male", "format": "T20",
                "status": "OBSERVED_RESEARCH_EVIDENCE_NOT_MODEL_CERTIFICATION", "counts": {"wwbb_matches": 0, "validation_failures": 0},
                "match_index": [{"match_id": "m"}], "seasons": {"2023/24": 1}, "source": {"archive": "test"}}
    players = {"a": {"batting": {"runs": 4}, "bowling": {"wickets": 0}, "matches": 1, "last_match_date": "2024-01-01"}}
    venues = {"V": {"matches": 1, "season_range": ["2023/24", "2023/24"], "first_innings": {"mean": 5},
                    "second_innings": {"mean": 4}, "chasing_win_percentage": 0,
                    "pitch_condition": "NOT VERIFIED", "boundary_dimensions": "NOT VERIFIED", "weather": "NOT VERIFIED", "source": "test"}}
    objects = {"evidence.json": json.dumps(evidence).encode(), "players.json": json.dumps(players).encode(), "venues.json": json.dumps(venues).encode()}
    manifest = {"schema_version": "disha.bbl.manifest.v1", "competition": "Big Bash League", "gender": "male", "format": "T20",
                "counts": {"wwbb_matches": 0}, "artifact_sha256": {name: hashlib.sha256(raw).hexdigest() for name, raw in objects.items()}}
    objects["manifest.json"] = json.dumps(manifest).encode()
    return {"prefix/" + key: value for key, value in objects.items()}


def test_api_split_artifacts_manifest_and_filters():
    objects = split_bundle()
    s3 = FakeS3(objects)
    assert read(s3, "bucket", "prefix/evidence.json", player_id="a")["player"]["batting"]["runs"] == 4
    with pytest.raises(KeyError, match="not found"):
        read(s3, "bucket", "prefix/evidence.json", player_id="missing")
    tampered = dict(objects)
    tampered["prefix/players.json"] = b"{}"
    with pytest.raises(ValueError, match="checksum mismatch"):
        read(FakeS3(tampered), "bucket", "prefix/evidence.json")


def test_scope_rejects_invalid_archive(tmp_path):
    path = tmp_path / "bad.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("w.json", json.dumps(scorecard(gender="female")))
    with pytest.raises(ValueError, match="scope/validation failure"):
        build_archive(path, b"identifier,name\n", b"identifier,name\n")

