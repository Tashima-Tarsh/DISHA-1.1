import pytest

from gl_engine.evidence_scoring import score_evidence
from gl_engine.platform_scoring import profile, score_with_profile


def test_dream11_profile_is_explicit_and_not_shared_with_other_platforms():
    result = score_with_profile("Dream11", match_format="T20", runs=10, is_playing=True)
    assert result["platform"] == "Dream11"
    assert result["scoring_equivalence_not_assumed"] is True
    assert result["total_points"] == 14


def test_hero11_uses_configured_dream11_instance_profile():
    from gl_engine.evidence_scoring import FIELDS
    stats = {**dict.fromkeys(FIELDS, 0), "runs": 10, "balls_faced": 8}
    inputs = dict(match_format="T20", role="BAT", appearance="STARTING_XI",
                  stats=stats, dismissed=False, evidence_source="test")
    dream11 = score_evidence(platform="Dream11", **inputs)
    hero11 = score_evidence(platform="HERO11", **inputs)
    assert hero11["base_points"] == dream11["base_points"] == 14
    assert hero11["platform"] == "HERO11"
    assert hero11["platform_scoring_status"] == "USER_CONFIGURED_DREAM11_INSTANCE"
    assert profile("HERO11")["rule_version"] == profile("Dream11")["rule_version"]
    assert profile("HERO11")["scoring_engine"] == "DREAM11_SHARED_OFFICIAL_PROFILE"
    assert profile("HERO11")["captain_multiplier"] == 2.0
    assert profile("HERO11")["vice_captain_multiplier"] == 1.5
    assert score_with_profile("HERO11", match_format="T20", runs=10, is_playing=True)["total_points"] == 14


def test_unknown_platform_fails_closed():
    with pytest.raises(ValueError, match="Unsupported"):
        profile("OTHER")
