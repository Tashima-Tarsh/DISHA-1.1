"""Check the frozen historical path and the bundled delivery increments."""
import unittest
from unittest.mock import patch

from gl_engine.intelligence import bbl_matchday as m


class DeliveryRefreshTests(unittest.TestCase):
    def test_cutoff(self):
        old = {"cutoff": "2025-12-14"}
        self.assertIs(m.matchday_prior(old, "2026-12-28"), old)

    def test_integrity(self):
        with patch.object(m, "DELIVERY_SHA256", "invalid"):
            with self.assertRaisesRegex(ValueError, "checksum"):
                m._delivery_update.__wrapped__()

    def test_delta(self):
        tables = ("base", "batter", "bowler")
        old = {k: [] for k in tables}
        old["base"] = [[["DEATH", False], [1] * 9]]
        old["catches"] = {"A": 2}
        new = m.matchday_prior(old, "2026-12-29")
        self.assertEqual(new["cutoff"], "2026-12-29")
        self.assertEqual(old["base"][0][1], [1] * 9)
        self.assertEqual(new["catches"], old["catches"])
        for name in tables:
            expected = 10622 + (9 if name == "base" else 0)
            self.assertEqual(sum(sum(v) for _, v in new[name]), expected)
            for _, v in new[name]:
                self.assertEqual(len(v), 9)
                self.assertGreaterEqual(min(v), 0)
