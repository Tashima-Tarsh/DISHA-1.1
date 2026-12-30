"""Verify all 17 Cricsheet-fitted universal phase cohorts & resolver routing."""
import json
from pathlib import Path
from gl_engine.ball_simulator import resolve_phase_cohort

COHORTS_EXPECTED = {
    "BBL", "WBBL", "IPL", "WPL", "SA20", "ILT20", "CPL", "PSL", "MLC",
    "T20_BLAST", "MALE_T20I_FM", "FEMALE_T20_FM", "FEMALE_T20_ALL",
    "MALE_ODI", "FEMALE_ODI", "THE_HUNDRED_M", "THE_HUNDRED_W",
}


def test_all_17_cohorts_present_and_normalized():
    p = Path(__file__).resolve().parents[1] / "gl_engine" / "data" / "calibrated_phase_priors.json"
    data = json.loads(p.read_text(encoding="utf-8"))
    cohorts = data["cohorts"]
    assert COHORTS_EXPECTED.issubset(set(cohorts))
    for ck in COHORTS_EXPECTED:
        c = cohorts[ck]
        assert c["matches"] >= 40
        for ph in ("POWERPLAY", "MIDDLE", "DEATH"):
            probs = c["phases"][ph]["probs"]
            assert len(probs) == 9
            assert all(x >= 0.0 for x in probs)
            assert abs(sum(probs) - 1.0) < 1e-4


def test_resolve_phase_cohort_routes_every_major_format_and_league():
    assert resolve_phase_cohort("male", "T20", "Big Bash League") == "BBL"
    assert resolve_phase_cohort("female", "T20", "Women's Big Bash League") == "WBBL"
    assert resolve_phase_cohort("male", "T20", "Indian Premier League") == "IPL"
    assert resolve_phase_cohort("female", "T20", "Women's Premier League") == "WPL"
    assert resolve_phase_cohort("male", "T20", "SA20") == "SA20"
    assert resolve_phase_cohort("male", "T20", "ILT20") == "ILT20"
    assert resolve_phase_cohort("male", "T20", "CPL") == "CPL"
    assert resolve_phase_cohort("male", "T20", "PSL") == "PSL"
    assert resolve_phase_cohort("male", "T20", "MLC") == "MLC"
    assert resolve_phase_cohort("male", "T20", "Vitality Blast") == "T20_BLAST"
    assert resolve_phase_cohort("male", "IT20") == "MALE_T20I_FM"
    assert resolve_phase_cohort("female", "IT20") == "FEMALE_T20_FM"
    assert resolve_phase_cohort("male", "ODI") == "MALE_ODI"
    assert resolve_phase_cohort("female", "ODI") == "FEMALE_ODI"
    assert resolve_phase_cohort("male", "T20", "The Hundred") == "THE_HUNDRED_M"
    assert resolve_phase_cohort("female", "T20", "The Hundred") == "THE_HUNDRED_W"
