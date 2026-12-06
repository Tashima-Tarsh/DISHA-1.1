import pytest
from gl_engine.evidence_scoring import FIELDS,score_evidence

def score(role="BAT", appearance="STARTING_XI", dismissed=False, fmt="T20", **values):
    return score_evidence(match_format=fmt,role=role,appearance=appearance,
                          stats={**dict.fromkeys(FIELDS,0),**values},dismissed=dismissed,
                          evidence_source="unit-test-only")

def test_role_duck_and_zero_ball_dismissal():
    assert score(dismissed=True)["base_points"]==2
    assert score(role="BOWL",dismissed=True)["base_points"]==4

def test_odi_boundary_and_wicket_profile():
    assert score(fmt="ODI",runs=4,fours=1,balls_faced=1,wickets=1,legal_balls=1)["base_points"]==42

def test_not_eligible_and_missing_inputs():
    assert score(appearance="NOT_ELIGIBLE")["base_points"]==0
    with pytest.raises(ValueError):
        score(appearance="NOT_ELIGIBLE",runs=1)
    with pytest.raises(ValueError):
        score(role="UNKNOWN")
    with pytest.raises(ValueError):
        score_evidence(match_format="T20",role="BAT",appearance="STARTING_XI",stats={},dismissed=False,evidence_source="unit-test-only")

def test_profile_scope_and_provenance():
    assert score()["historical_contest_reconciled"] is False
    with pytest.raises(ValueError):
        score(fmt="T10")
