import pytest

from gl_engine.evidence_scoring import score_evidence
from gl_engine.platform_scoring import profile, score_with_profile


def test_dream11_profile_is_explicit_and_not_shared_with_other_platforms():
    result = score_with_profile("Dream11", match_format="T20", runs=10, is_playing=True)
    assert result["platform"] == "Dream11"
    assert result["scoring_equivalence_not_assumed"] is True
    assert result["total_points"] == 14


def test_hero11_cannot_inherit_dream11_scoring():
    with pytest.raises(ValueError, match="HERO11 requires"):
        profile("HERO11")
    with pytest.raises((NotImplementedError, ValueError)):
        score_evidence(platform="HERO11", match_format="T20", role="BAT",
                       appearance="STARTING_XI", stats={}, dismissed=False,
                       evidence_source="test")


def test_unknown_platform_fails_closed():
    with pytest.raises(ValueError, match="Unsupported"):
        profile("OTHER")
