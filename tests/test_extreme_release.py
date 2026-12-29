import copy
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gl_engine/intelligence"))
import extreme_release as release
sys.path.pop(0)


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.old = json.loads((ROOT / "gl_engine/intelligence/bbl_extremes.json").read_text())
        self.old["through"] = "2025-01-01"
        self.new = dict(self.old, through="2025-01-02", matches=self.old["matches"]+1)

    def test_bootstrap_and_compare_swap(self):
        s3 = Mock()
        s3.exceptions.NoSuchKey = KeyError
        def read(**kwargs):
            return dict(ETag="before", Body=io.BytesIO(s3.put_object.call_args.kwargs["Body"]))
        def get(**kwargs):
            if not s3.put_object.called:
                raise KeyError()
            return read()
        s3.get_object.side_effect = get
        release.promote(s3, "bucket", self.old, self.old, "a", True)
        self.assertEqual(s3.put_object.call_args.kwargs["IfNoneMatch"], "*")
        release.promote(s3, "bucket", self.new, self.old, "b")
        self.assertEqual(s3.put_object.call_args.kwargs["IfMatch"], "before")
        release.promote(s3, "bucket", self.old, self.old, "c")
        release.promote(s3, "bucket", self.old, self.old, "d", True)
        self.assertEqual(s3.put_object.call_count, 2)

    def test_rejection(self):
        bad = copy.deepcopy(self.new)
        bad["validation"]["brier"] += .0001
        self.assertFalse(release.improves(bad, self.old))
        bad["validation"]["brier"] = 1
        with self.assertRaises(ValueError):
            release.skill(bad)
        with self.assertRaises(ValueError):
            release.unpack(json.dumps(dict(schema=1, sha256="wrong", model=self.old)))

    @patch.dict("os.environ", AWS_LAMBDA_FUNCTION_NAME="test", DATA_BUCKET="bucket")
    @patch.object(release, "active")
    def test_no_future_history(self, active):
        active.return_value = self.new
        self.assertEqual(release.select(self.old, "2025-01-02")[1], "packaged")
        self.assertEqual(release.select(self.old, "2025-01-03")[1], "S3")
        active.side_effect = TimeoutError()
        self.assertEqual(release.select(self.old, "2025-01-03")[1], "packaged")
