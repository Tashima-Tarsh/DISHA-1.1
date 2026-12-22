"""Deterministic synthetic contract tests; no real contest accuracy is asserted."""
import copy
import io
from datetime import datetime, timezone
from decimal import Decimal
import json
import unittest

from gl_engine.intelligence import fantasy_evidence, research_records


class MemoryS3:
    def __init__(self):
        self.objects = {}

    def put_object(self, **kwargs):
        assert kwargs["IfNoneMatch"] == "*"
        if kwargs["Key"] in self.objects:
            error = Exception("already exists")
            error.response = {"Error": {"Code": "PreconditionFailed"}}
            raise error
        self.objects[kwargs["Key"]] = kwargs["Body"]

    def get_object(self, **kwargs):
        if kwargs["Key"] not in self.objects:
            error = Exception("missing")
            error.response = {"Error": {"Code": "NoSuchKey"}}
            raise error
        raw = self.objects[kwargs["Key"]]
        return {"Body": io.BytesIO(raw), "ContentLength": len(raw)}


IDS = [
    "abb83e27", "647e7d44", "5cdf8304", "e38bce7a", "bc2d4f2e",
    "1b04e02b", "e1b9f3a9", "ffe699c0", "1a2676c5", "00cda8e4", "3f9ec1d2",
]
NOW = datetime(2026, 12, 22, 13, tzinfo=timezone.utc)


def evidence(captain="1b04e02b", vice="e1b9f3a9"):
    return {
        "schema_version": "disha.fantasy.evidence.v1",
        "attestation_status": "CALLER_ATTESTED",
        "match_id": "1545506",
        "platform": "HERO11",
        "contest_id": None,
        "entry_id": None,
        "contest_lock_at": None,
        "source": "Caller says both teams locked; exact locked entry IDs and lock timestamp not supplied",
        "team": {
            "player_ids": list(IDS),
            "captain_id": captain,
            "vice_captain_id": vice,
        },
        "rules": {
            "captain_multiplier": "2",
            "vice_multiplier": "1.5",
            "credit_target": "83.5",
            "source": "Caller-transcribed Hero11 screenshots; scoring equivalence not independently verified",
        },
        "independently_verified": False,
        "actual_contest_rank_calibrated": False,
        "unresolved": ["contest_id", "entry_id", "contest_lock_at"],
    }


def saved_record(s3, value=None):
    owner = research_records.PUBLIC_OWNER
    saved = fantasy_evidence.save_team(s3, "test-bucket", owner, value or evidence(),
                                       recorded_at="2026-12-22T08:00:00+00:00")
    return research_records.load(s3, "test-bucket", owner, saved["record_id"])


def completed_result():
    return {
        "match_id": "1545506",
        "platform": "HERO11",
        "contest_id": None,
        "result_source": "synthetic completed leaderboard fixture",
        "result_at": "2026-12-22T12:00:00+00:00",
        "expected_entries": 3,
        "target_entry_id": "caller-entry-1",
        "player_points": {pid: 10 for pid in IDS},
        "entries": [
            {"entry_id": "caller-entry-1", "actual_points": "125"},
            {"entry_id": "other-1", "actual_points": "125"},
            {"entry_id": "other-2", "actual_points": "126"},
        ],
    }


class FantasyEvidenceTests(unittest.TestCase):
    def test_locked_team_preserves_unresolved_metadata_and_immutable_save(self):
        s3 = MemoryS3()
        owner = research_records.PUBLIC_OWNER
        report = fantasy_evidence.validate_team_evidence(evidence())
        saved = fantasy_evidence.save_team(s3, "test-bucket", owner, report,
                                           recorded_at="2026-12-22T08:00:00+00:00")
        self.assertEqual(saved["kind"], "team")
        loaded = research_records.load(s3, "test-bucket", owner, saved["record_id"])
        self.assertIsNone(loaded["report"]["contest_id"])
        self.assertIsNone(loaded["report"]["entry_id"])
        self.assertIsNone(loaded["report"]["contest_lock_at"])
        self.assertFalse(loaded["report"]["independently_verified"])
        self.assertEqual(loaded["report"]["team"]["captain_id"], "1b04e02b")
        self.assertEqual(loaded["report"]["team"]["vice_captain_id"], "e1b9f3a9")
        # Saving later does not create a false pre-lock timestamp or a second record.
        again = fantasy_evidence.save_team(s3, "test-bucket", owner, report,
                                           recorded_at="2026-12-22T08:01:00+00:00")
        self.assertEqual(saved["record_id"], again["record_id"])
        self.assertEqual(again["recorded_at"], saved["recorded_at"])
        self.assertEqual(len(s3.objects), 1)

    def test_changed_cvc_creates_separate_immutable_record(self):
        s3 = MemoryS3()
        first = saved_record(s3)
        changed = evidence(captain="ffe699c0", vice="1b04e02b")
        second = saved_record(s3, changed)
        self.assertNotEqual(first["record_id"], second["record_id"])
        self.assertEqual(len(s3.objects), 2)

    def test_changed_credit_target_creates_separate_immutable_record(self):
        s3 = MemoryS3()
        first = saved_record(s3)
        changed = evidence()
        changed["rules"]["credit_target"] = "82.5"
        second = saved_record(s3, changed)
        self.assertNotEqual(first["record_id"], second["record_id"])
        self.assertEqual(first["report"]["rules"]["credit_target"], "83.5")

    def test_supplied_locked_team_documents_validate(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1] / "docs" / "evidence"
        reports = []
        for filename in ("six-ren-team-1-rogers-c-dwarshuis-vc.json",
                         "six-ren-team-2-jordan-c-rogers-vc.json"):
            report = fantasy_evidence.validate_team_evidence(json.loads((root / filename).read_text()))
            reports.append(report)
            self.assertEqual(report["team"]["player_ids"], IDS)
            self.assertIn("official_hero11_scoring_rule_version", report["unresolved"])
            self.assertIsNone(report["contest_id"])
        self.assertNotEqual(reports[0]["team"]["captain_id"], reports[1]["team"]["captain_id"])

    def test_rejects_missing_or_inconsistent_team_evidence(self):
        bad_cases = []
        row = evidence()
        del row["match_id"]
        bad_cases.append(row)
        row = evidence()
        row["team"]["player_ids"][0] = row["team"]["player_ids"][1]
        bad_cases.append(row)
        row = evidence()
        row["team"]["vice_captain_id"] = row["team"]["captain_id"]
        bad_cases.append(row)
        row = evidence()
        row["rules"]["vice_multiplier"] = "2"
        bad_cases.append(row)
        row = evidence()
        row["rules"]["captain_multiplier"] = "NaN"
        bad_cases.append(row)
        row = evidence()
        row["rules"]["credit_target"] = Decimal("83.5")
        bad_cases.append(row)
        row = evidence()
        row["independently_verified"] = True
        bad_cases.append(row)
        row = evidence()
        row["attestation_status"] = "PRE_LOCK_VERIFIED"
        bad_cases.append(row)
        row = evidence()
        row["team"]["player_ids"] = row["team"]["player_ids"][:-1]
        bad_cases.append(row)
        row = evidence()
        row["team"]["player_ids"][0] = []
        bad_cases.append(row)
        row = evidence()
        row["unresolved"] = ["contest_id"]
        row["contest_id"] = "known-contest"
        bad_cases.append(row)
        row = evidence()
        row["unresolved"] = ["entry_id", "contest_lock_at"]
        bad_cases.append(row)
        row = evidence()
        row["contest_lock_at"] = "not-a-timestamp"
        bad_cases.append(row)
        for bad in bad_cases:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fantasy_evidence.validate_team_evidence(bad)

    def test_reconciliation_requires_saved_team_record(self):
        with self.assertRaisesRegex(ValueError, "Immutable saved team record"):
            fantasy_evidence.reconcile_result(evidence(), completed_result(), now=NOW)
        s3 = MemoryS3()
        loaded = saved_record(s3)
        result = fantasy_evidence.reconcile_result(loaded, completed_result(), now=NOW)
        self.assertEqual(result["team_record_id"], loaded["record_id"])
        self.assertEqual(result["stored_team_sha256"],
                         fantasy_evidence.stored_team_digest(loaded))

    def test_result_reconciliation_exact_points_rank_and_ties(self):
        s3 = MemoryS3()
        result = fantasy_evidence.reconcile_result(saved_record(s3), completed_result(), now=NOW)
        self.assertEqual(result["actual_points"], "125")
        self.assertEqual(result["rank"], 2)
        self.assertEqual(result["tied_entries"], 2)
        self.assertFalse(result["sole_rank_one"])
        self.assertFalse(result["tied_rank_one"])
        # A tie below rank 1 is not a tied-first result.
        self.assertFalse(result["actual_contest_rank_calibrated"])
        self.assertFalse(result["source_independently_verified"])
        self.assertEqual(result["target_entry_association"], "CALLER_ATTESTED_UNRESOLVED_SAVED_ENTRY_ID")

    def test_tied_first_is_distinct_from_lower_rank_tie(self):
        s3 = MemoryS3()
        result_data = completed_result()
        result_data["expected_entries"] = 2
        result_data["target_entry_id"] = "mine"
        result_data["entries"] = [{"entry_id": "mine", "actual_points": "125"},
                                  {"entry_id": "other", "actual_points": "125"}]
        result = fantasy_evidence.reconcile_result(saved_record(s3), result_data, now=NOW)
        self.assertEqual(result["rank"], 1)
        self.assertEqual(result["tied_entries"], 2)
        self.assertFalse(result["sole_rank_one"])
        self.assertTrue(result["tied_rank_one"])

    def test_result_requires_complete_authentic_shape_not_authenticity_claim(self):
        s3 = MemoryS3()
        loaded = saved_record(s3)
        base = completed_result()
        base["expected_entries"] = 1
        base["player_points"] = {pid: 0 for pid in IDS}
        base["target_entry_id"] = "mine"
        base["entries"] = [{"entry_id": "mine", "actual_points": "0"}]
        with self.assertRaisesRegex(ValueError, "complete leaderboard"):
            fantasy_evidence.reconcile_result(loaded, base, now=NOW)
        base["expected_entries"] = 2
        # All base player scores are zero; opponent must score below zero for sole first.
        base["entries"].append({"entry_id": "other", "actual_points": "-1"})
        result = fantasy_evidence.reconcile_result(loaded, base, now=NOW)
        self.assertEqual(result["rank"], 1)
        self.assertTrue(result["sole_rank_one"])
        self.assertFalse(result["actual_contest_rank_calibrated"])

    def test_result_must_match_saved_match_contest_and_entry_identity(self):
        s3 = MemoryS3()
        team_input = evidence()
        team_input.update(contest_id="contest-1", entry_id="entry-A", contest_lock_at="2026-12-22T08:00:00+00:00")
        team_input["unresolved"] = []
        loaded = saved_record(s3, team_input)
        loaded["recorded_at"] = "2026-12-22T07:00:00+00:00"
        result_data = completed_result()
        result_data.update(contest_id="contest-1", target_entry_id="entry-A")
        result_data["entries"][0]["entry_id"] = "entry-A"
        valid = fantasy_evidence.reconcile_result(loaded, result_data, now=NOW)
        self.assertEqual(valid["target_entry_association"], "SAVED_ENTRY_ID_MATCH")
        for field, value in (("match_id", "other-match"), ("platform", "OTHER"),
                             ("contest_id", "contest-2"), ("target_entry_id", "entry-B")):
            changed = copy.deepcopy(result_data)
            changed[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "does not match"):
                fantasy_evidence.reconcile_result(loaded, changed, now=NOW)

    def test_result_must_follow_known_lock_and_saved_team_timestamp(self):
        s3 = MemoryS3()
        team_input = evidence()
        team_input["contest_lock_at"] = "2026-12-22T08:00:00+00:00"
        team_input["unresolved"] = ["contest_id", "entry_id"]
        loaded = saved_record(s3, team_input)
        loaded["recorded_at"] = "2026-12-22T07:00:00+00:00"
        result_data = completed_result()
        result_data["result_at"] = "2026-12-22T08:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "must follow contest lock"):
            fantasy_evidence.reconcile_result(loaded, result_data, now=NOW)
        loaded["recorded_at"] = "2026-12-22T08:00:00+00:00"
        result_data["result_at"] = "2026-12-22T12:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "before contest lock"):
            fantasy_evidence.reconcile_result(loaded, result_data, now=NOW)

    def test_forecast_result_cannot_mutate_original_saved_record(self):
        s3 = MemoryS3()
        original = saved_record(s3)
        before = copy.deepcopy(original)
        base = completed_result()
        base["expected_entries"] = 2
        base["player_points"] = {pid: 0 for pid in IDS}
        base["target_entry_id"] = "mine"
        base["entries"] = [{"entry_id": "mine", "actual_points": "0"},
                           {"entry_id": "other", "actual_points": "14"}]
        fantasy_evidence.reconcile_result(original, base, now=NOW)
        self.assertEqual(original, before)


if __name__ == "__main__":
    unittest.main()
