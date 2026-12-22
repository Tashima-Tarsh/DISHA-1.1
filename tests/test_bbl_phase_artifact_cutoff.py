"""Regression for the BBL artifact cutoff lost at runtime."""
from copy import deepcopy
import unittest
from gl_engine.intelligence.full_match_calibration import phase_targets_from_artifact

ARTIFACT = {"schema_version": "disha.full-match.bbl.calibration.v1",
            "cutoff": "2024-01-01",
            "phase_targets": {phase: {"expected_runs": 1.2, "wicket_rate": .05}
                              for phase in ("POWERPLAY", "MIDDLE", "DEATH")}}


class CalibrationArtifactTest(unittest.TestCase):
    def test_cutoff_preserved_for_fixture_check(self):
        result = phase_targets_from_artifact(ARTIFACT)
        self.assertEqual(result["cutoff"], "2024-01-01")
        self.assertEqual(result["POWERPLAY"], ARTIFACT["phase_targets"]["POWERPLAY"])

    def test_missing_or_invalid_cutoff_fails(self):
        for value in (None, "", "future", 2024):
            with self.subTest(value=value), self.assertRaises(ValueError):
                phase_targets_from_artifact({**ARTIFACT, "cutoff": value})

    def test_missing_phase_fails(self):
        fixture = deepcopy(ARTIFACT)
        del fixture["phase_targets"]["DEATH"]
        with self.assertRaises(ValueError):
            phase_targets_from_artifact(fixture)

    def test_bad_rates_fail(self):
        fixture = deepcopy(ARTIFACT)
        fixture["phase_targets"]["MIDDLE"]["wicket_rate"] = 1.1
        with self.assertRaises(ValueError):
            phase_targets_from_artifact(fixture)
