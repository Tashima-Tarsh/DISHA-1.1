import pytest
from scripts.run_competition_retrospective import cohort, phase_for

def test_competition_format_separation():
    assert cohort({"gender":"male","event":{"name":"Indian Premier League"},"match_type":"T20","overs":20,"balls_per_over":6})=="IPL"
    assert cohort({"gender":"male","event":{"name":"The Hundred Men's Competition"},"match_type":"T20","overs":20,"balls_per_over":5})=="HUNDRED"
    assert cohort({"gender":"male","event":{},"team_type":"international","match_type":"ODI","overs":50,"balls_per_over":6})=="ODI"
    assert cohort({"gender":"female","event":{"name":"Indian Premier League"},"match_type":"T20","overs":20,"balls_per_over":6}) is None

def test_format_phase_boundaries():
    assert phase_for(4,"HUNDRED")=="POWERPLAY"
    assert phase_for(5,"HUNDRED")=="MIDDLE"
    assert phase_for(15,"HUNDRED")=="DEATH"
    assert phase_for(9,"ODI")=="POWERPLAY"
    assert phase_for(10,"ODI")=="MIDDLE"
    assert phase_for(40,"ODI")=="DEATH"
    with pytest.raises(ValueError):phase_for(20,"HUNDRED")
