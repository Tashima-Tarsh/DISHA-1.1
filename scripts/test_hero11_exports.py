from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.parse_hero11_pdfs_v2 import DEFAULT_MATCH_GROUPS, discover_exports


class TestHeroExports(unittest.TestCase):
    def test_legacy_and_new_match(self):
        with TemporaryDirectory() as root:
            folder = Path(root)
            for files in DEFAULT_MATCH_GROUPS.values():
                for name in files:
                    (folder / name).touch()
            self.assertEqual(discover_exports(folder), DEFAULT_MATCH_GROUPS)
            for part in range(10, 0, -1):
                (folder / f"new_match_rank_{part}.pdf").touch()
            groups = discover_exports(folder)
            self.assertEqual(len(groups), 17)
            self.assertEqual(groups["new_match"][-1], "new_match_rank_10.pdf")

    def test_reject_missing_duplicate_or_ambiguous_parts(self):
        for name in ("a_rank_3.pdf", "a_rank_1 (1).pdf", "a__other_rank_2.pdf"):
            with self.subTest(name=name), TemporaryDirectory() as root:
                folder = Path(root)
                (folder / "a_rank_1.pdf").touch()
                (folder / name).touch()
                with self.assertRaises(ValueError):
                    discover_exports(folder)
