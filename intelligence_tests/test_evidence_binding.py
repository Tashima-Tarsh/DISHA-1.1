import pytest

from gl_engine.intelligence.evidence_binding import bind_analysis


def record():
    return {"kind": "analysis", "record_id": "a" * 32,
            "request": {"fixture": {"match_id": "m1"}, "rules": {"credit_budget": 100}}}


def test_unchanged_analysis_binds_and_pool_changes_do_not_change_identity():
    bound = bind_analysis(record(), fixture={"match_id": "m1"}, pool=[], rules={"credit_budget": 100})
    assert bound["stale"] is False


def test_material_change_is_rejected_not_silently_reused():
    with pytest.raises(ValueError, match="stale"):
        bind_analysis(record(), fixture={"match_id": "changed"}, pool=[], rules={"credit_budget": 100})
    with pytest.raises(ValueError, match="stale"):
        bind_analysis(record(), fixture={"match_id": "m1"}, pool=[], rules={"credit_budget": 90})
