import pytest
from gl_engine.evidence_scoring import FIELDS, RULE_VERSION, reconcile_player_points

def inputs():
    return dict(match_id="m",player_id="p",match_format="T20",role="BAT",
                appearance="STARTING_XI",stats={**dict.fromkeys(FIELDS,0),"runs":30,"fours":2,"sixes":1,"balls_faced":20},
                dismissed=False,evidence_source="test-only")

def platform(**overrides):
    return {**dict(match_id="m",player_id="p",rule_version=RULE_VERSION,
                   record_kind="CONTEST_EXPORT",source="test-only",raw_sha256="a"*64,points=54),
            **overrides}

def test_reconstructed_points_do_not_assert_platform_evidence():
    r=reconcile_player_points(**inputs())
    assert r["reconstructed"]["base_points"]==54
    assert r["platform_points_status"]=="NOT_SUPPLIED"
    assert r["independent_platform_ground_truth"] is False

def test_arithmetic_match_and_role_credit_status_are_separate():
    r=reconcile_player_points(**inputs(),platform_record=platform(role="BAT",credits=8.5))
    assert r["arithmetic_reconciliation"]=="MATCH"
    assert r["platform_role_status"]=="SUPPLIED_MATCH"
    assert r["platform_credits_status"]=="SUPPLIED_UNVERIFIED"
    assert r["independent_platform_ground_truth"] is False

def test_profile_role_and_score_mismatch():
    assert reconcile_player_points(**inputs(),platform_record=platform(rule_version="legacy"))["arithmetic_reconciliation"]=="INCOMPATIBLE_RULE_PROFILE"
    assert reconcile_player_points(**inputs(),platform_record=platform(role="BOWL"))["arithmetic_reconciliation"]=="ROLE_MISMATCH"
    assert reconcile_player_points(**inputs(),platform_record=platform(points=52))["difference"]==2
    with pytest.raises(ValueError):
        reconcile_player_points(**inputs(),platform_record=platform(player_id="other"))

def test_public_reconstruction_is_not_contest_ground_truth():
    r=reconcile_player_points(**inputs(),platform_record=platform(record_kind="SCORECARD_RECONSTRUCTION"))
    assert r["platform_points_status"]=="EXTERNAL_RECONSTRUCTION_NOT_CONTEST_GROUND_TRUTH"
    assert not r["independent_platform_ground_truth"]
