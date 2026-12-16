import json
from scripts.bbl_confirmation_inventory import eligible, inventory


def document(day="2025-12-15", size=11):
    return {"info": {"dates": [day], "event": {"name": "Big Bash League"},
                      "gender": "male", "match_type": "T20", "outcome": {"winner": "A"},
                      "players": {"A": ["a"] * size, "B": ["b"] * size},
                      "registry": {"people": {"a": "a", "b": "b"}}}}


def test_eligibility_requires_post_freeze_two_elevens_and_registry():
    assert eligible(document())[0] is True
    assert eligible(document(size=12)) == (False, "SOURCE_SQUAD_NOT_TWO_ELEVENS")
    assert eligible(document(day="2025-01-01")) == (False, "PRE_FREEZE")
    no_result = document()
    no_result["info"]["outcome"]["method"] = "D/L"
    assert eligible(no_result) == (False, "ADJUSTED_RESULT")


def test_inventory_does_not_convert_insufficient_matches_to_confirmation(tmp_path):
    (tmp_path / "m.json").write_text(json.dumps(document()))
    report = inventory(tmp_path)
    assert report["eligible_count"] == 1
    assert report["confirmation_used_for_selection"] is None
    assert report["confirmation_overlap_checked"] is False
    assert report["status"] == "ELIGIBILITY_ONLY_NOT_PREDICTION_OR_CERTIFICATION"
