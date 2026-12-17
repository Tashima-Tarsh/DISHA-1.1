from scripts.run_bbl_scientific_qualification import available, evaluation_eligibility

def test_late_scorecard_is_valid_retrospective_outcome_not_prematch_input():
    document={"info":{"dates":["2025-01-01"],"toss":{"winner":"A","decision":"bat"},"players":{"A":["a"],"B":["b"]}},"meta":{"created":"2025-01-02"}}
    assert not available(document,"2025-01-01")
    assert evaluation_eligibility(document,"development",retrospective_development=True)[0]
    assert not evaluation_eligibility(document,"development")[0]
    assert not evaluation_eligibility(document,"confirmation",retrospective_development=True)[0]

def test_retrospective_requires_fixture_metadata():
    assert not evaluation_eligibility({"info":{}},"calibration",retrospective_development=True)[0]
