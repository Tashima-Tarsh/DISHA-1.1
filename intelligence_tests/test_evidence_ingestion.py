import hashlib
import pytest

from gl_engine.intelligence.evidence_ingestion import (
    SCHEMA, missing_fields, persisted_record, scoring_profile, source_snapshot,
    validate_envelope, validate_pre_lock,
)


def document(kind="PLATFORM_OBSERVED"):
    return {
        "schema": SCHEMA,
        "kind": kind,
        "match_id": "match-1",
        "platform": "Dream11",
        "observed_at": "2026-12-23T10:00:00Z",
        "source": source_snapshot(
            source_url="https://www.dream11.com/cricket/fantasy/points-system",
            raw=b"authorized source snapshot",
            retrieved_at="2026-12-23T10:00:00Z",
            license_note="Public page reviewed for research; not a contest export",
        ),
        "players": [{
            "player_id": "p1",
            "actual_fantasy_points": 80,
            "credits": 9.5,
            "selection_pct": 40,
            "captain_pct": 8,
            "vice_captain_pct": 5,
            "role": "BAT",
            "eligibility": "STARTING_XI",
        }],
    }


def test_pre_lock_envelope_and_missing_targets_are_explicit():
    result = validate_pre_lock(document(), contest_lock_at="2026-12-23T12:00:00Z")
    assert result["contest_lock_at"] == "2026-12-23T12:00:00Z"
    missing = missing_fields(document())
    assert missing["training_eligibility"]["fantasy_points_calibration"] is True
    assert missing["training_eligibility"]["ownership_calibration"] is True
    assert missing["training_eligibility"]["contest_rank_calibration"] is False
    assert missing["training_eligibility"]["profitability_evaluation"] is False


def test_reconstructed_points_are_not_official_observations():
    record = persisted_record(document("RECONSTRUCTED_SCORECARD"))
    assert record["reconstructed_not_official_points"] is True
    assert record["official_platform_points_observed"] is False
    assert record["caller_attested_not_independently_verified"] is False
    raw = __import__('json').dumps(record["payload"], sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    assert hashlib.sha256(raw).hexdigest() == record["evidence_id"]


def test_future_and_duplicate_evidence_fails_closed():
    with pytest.raises(ValueError, match="precede contest lock"):
        validate_pre_lock(document(), contest_lock_at="2026-12-23T09:00:00Z")
    duplicate = document()
    duplicate["players"].append(dict(duplicate["players"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        validate_envelope(duplicate)


def test_zero_is_not_inferred_for_missing_ownership():
    value = document()
    del value["players"][0]["captain_pct"]
    del value["players"][0]["vice_captain_pct"]
    missing = missing_fields(value)
    assert missing["missing"]["captain_pct"] == ["p1"]
    assert missing["missing"]["vice_captain_pct"] == ["p1"]
    assert "captain_pct" not in value["players"][0]


def test_prediction_and_synthetic_fields_do_not_require_opponent_compositions():
    from gl_engine.intelligence.evidence_readiness_report import readiness
    value = document()
    del value["players"][0]["captain_pct"]
    del value["players"][0]["vice_captain_pct"]
    result = readiness(value)
    assert result["cricket_prediction_pipeline_blocked"] is False
    assert result["synthetic_field_policy"]["available_without_opponent_compositions"] is True
    assert result["synthetic_field_policy"]["missing_cvc_are_neutral_priors_not_zero_observations"] is True
    assert "opponent_compositions" not in result["blocked_models"]
    assert "Not required" in result["collection_required"]["opponent_compositions"]


def test_scoring_profile_is_dated_and_not_contest_truth():
    profile = scoring_profile("T20")
    assert profile["captain_multiplier"] == 2
    assert profile["vice_captain_multiplier"] == 1.5
    assert profile["reconstructed_points_are_not_official_contest_points"] is True
    with pytest.raises(ValueError):
        scoring_profile("T10")
