"""Temporal boundary and integrity of BBL delivery updates."""
import gzip
import hashlib
import io
import json
import unittest
from unittest.mock import Mock, patch

from gl_engine.intelligence import bbl_matchday as m


class DeliveryRefreshTests(unittest.TestCase):
    def test_before_cutoff_keeps_frozen_prior_without_read(self):
        s3 = Mock()
        old = {"base": [], "cutoff": "2025-12-14"}
        self.assertIs(m.matchday_prior(s3, old, "2026-12-28"), old)
        s3.get_object.assert_not_called()

    def test_invalid_checksum_fails(self):
        s3 = Mock()
        s3.get_object.return_value = {"Body": io.BytesIO(b"bad")}
        with self.assertRaisesRegex(ValueError, "checksum"):
            m.matchday_prior(s3, {}, "2026-12-29")

    def test_future_update_preserves_fielding_and_does_not_mutate(self):
        old = {"base": [], "catches": {"A": 2}}
        data = dict(matches=666, deliveries=149954, cutoff="2026-12-29",
                    alpha=100, base=[1], batter=[], bowler=[], catches={})
        raw = gzip.compress(json.dumps(data).encode())
        s3 = Mock()
        s3.get_object.return_value = {"Body": io.BytesIO(raw)}
        with patch.object(m, "DELIVERY_SHA256", hashlib.sha256(raw).hexdigest()):
            new = m.matchday_prior(s3, old, "2026-12-29")
        self.assertEqual(old["base"], [])
        self.assertEqual(new["base"], [1])
        self.assertEqual(new["catches"], old["catches"])
        s3.get_object.assert_called_once_with(Bucket=m.BUCKET, Key=m.DELIVERY_KEY)
