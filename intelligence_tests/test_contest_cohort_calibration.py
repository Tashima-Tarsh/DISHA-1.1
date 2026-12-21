"""Synthetic regressions for descriptive all-band saved-result calibration."""
import math
import unittest
from gl_engine.intelligence.contest_cohort_calibration import aggregate


class CohortBandsTests(unittest.TestCase):
    def entry(self, top5=None, contest="one"):
        return {"kind": "result", "report": {
            "status": "COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED",
            "result_source": "caller-attested contest export",
            "platform": "Dream11", "contest_id": contest, "match_id": "example",
            "observed_entries": 1000, "expected_entries": 1000,
            "selection_and_score_reconciled": True,
            "team_recorded_at": "2026-01-01T09:00:00Z",
            "contest_lock_at": "2026-01-01T10:00:00Z",
            "result_at": "2026-01-01T15:00:00Z",
            "rank": 4, "sole_rank_one": False, "tied_rank_one": False,
            "calibration": {
                "status": "SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION",
                "predicted_sole_probability": .01, "predicted_tied_probability": .02,
                "predicted_top_5_probability": top5,
                "predicted_top_10_probability": .30,
                "predicted_top_1_percent_probability": .30,
            },
        }}

    def test_top5_and_log_loss(self):
        result = aggregate([self.entry(.2), self.entry(None, "legacy")])
        metrics = result["groups"]["SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"]
        self.assertEqual(metrics["top_5"]["contests"], 1)
        self.assertAlmostEqual(metrics["top_5"]["brier"], .64)
        self.assertAlmostEqual(metrics["top_5"]["log_loss"], -math.log(.2))
        self.assertAlmostEqual(metrics["sole_first"]["log_loss"], -math.log(.99))
        self.assertFalse(result["qualified"])

    def test_legacy_top5_is_unsupported_not_zero(self):
        metrics = aggregate([self.entry()])["groups"]["SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"]
        self.assertEqual(metrics["top_5"]["status"], "UNSUPPORTED_LEGACY_RECORDS")
