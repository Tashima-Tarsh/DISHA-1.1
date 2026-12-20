from copy import deepcopy
import unittest

from scripts.reconcile_bbl_historical_exposure import reconcile


class ReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.manifest = {"archive_sha256": "x", "score_profile": "dream11", "matches": 2}
        self.index = [
            {"match_id": mid, "scorecard_sha256": mid, "date": "2026-01-01",
             "season": "2025/26", "status": "SCORED_RELAXED_SOURCE_XI"}
            for mid in ("A", "B")
        ]
        self.exposure = {"latest_archive_sha256": "x", "matches": [
            {"match_id": "A", "raw_sha256": "A", "dates": ["2026-01-01"],
             "source_exposure": [{"source": "example"}],
             "disposition": "POTENTIALLY_EXPOSED"},
            {"match_id": "B", "raw_sha256": "B", "dates": ["2026-01-01"],
             "source_exposure": [],
             "disposition": "UNRECONCILED_NOT_CONFIRMED_UNTOUCHED"},
        ]}

    def test_reconciliation_never_qualifies(self):
        report = reconcile(self.index, self.manifest, self.exposure)
        self.assertEqual(report["verified_scorecard_hashes"], 2)
        self.assertEqual(report["qualification_count_increment"], 0)
        self.assertTrue(all(not row["independent_qualification"] for row in report["matches"]))

    def test_mismatched_archive_or_match_hash_fails(self):
        bad = deepcopy(self.exposure)
        bad["latest_archive_sha256"] = "wrong"
        with self.assertRaises(ValueError):
            reconcile(self.index, self.manifest, bad)
        bad = deepcopy(self.exposure)
        bad["matches"][0]["raw_sha256"] = "wrong"
        with self.assertRaises(ValueError):
            reconcile(self.index, self.manifest, bad)

    def test_missing_duplicate_and_invalid_status_fail(self):
        with self.assertRaises(ValueError):
            reconcile(self.index[:1], self.manifest, self.exposure)
        with self.assertRaises(ValueError):
            reconcile(self.index + self.index[:1], self.manifest, self.exposure)
        bad = deepcopy(self.exposure)
        bad["matches"][1]["disposition"] = "QUALIFIED"
        with self.assertRaises(ValueError):
            reconcile(self.index, self.manifest, bad)


if __name__ == "__main__":
    unittest.main()
