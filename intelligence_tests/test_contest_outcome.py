"""Synthetic contract tests; no assertion of real-world rank performance."""
import copy
import unittest
from gl_engine.intelligence.contest_outcome import reconcile, entry_ids_digest


class ContestOutcomeTests(unittest.TestCase):
    def setup_data(self):
        ids = [f"p{i}" for i in range(11)]
        analysis = {"kind": "analysis", "record_id": "analysis-1", "match_id": "match-1",
                    "recorded_at": "2026-01-01T01:00:00Z"}
        team = {"kind": "team", "record_id": "team-1", "forecast_id": "analysis-1",
                "match_id": "match-1", "recorded_at": "2026-01-01T01:01:00Z",
                "request": {"mode": "GL_JOINT", "rules": {"captain_multiplier": 2, "vice_multiplier": 1.5}},
                "report": {"constraints_verified": True, "players": [{"id": p} for p in ids],
                           "captain": ids[0], "vice_captain": ids[1]}}
        evidence = {"platform": "Dream11", "contest_id": "synthetic-1", "match_id": "match-1",
                    "contest_lock_at": "2026-01-01T01:02:00Z", "result_at": "2026-01-01T05:00:00Z",
                    "result_source": "synthetic test fixture", "target_entry_id": "mine", "expected_entries": 3,
                    "target_lineup": {"player_ids": ids, "captain_id": ids[0], "vice_captain_id": ids[1]},
                    "player_points": {p: 10 for p in ids},
                    "entries": [{"entry_id": "mine", "actual_points": 125},
                                {"entry_id": "opp1", "actual_points": 100},
                                {"entry_id": "opp2", "actual_points": 124}]}
        return team, analysis, evidence

    def test_sole_rank_one_arithmetic_but_not_authenticity(self):
        t,a,e = self.setup_data()
        r = reconcile(t,a,e)
        self.assertEqual(r["rank"], 1)
        self.assertTrue(r["sole_rank_one"])
        self.assertFalse(r["source_independently_verified"])
        self.assertFalse(r["guaranteed_future_rank_one"])
        self.assertEqual(r["calibration"]["status"], "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION")

    def test_tied_rank_one_and_loss(self):
        t,a,e = self.setup_data()
        e["entries"][1]["actual_points"] = 125
        r = reconcile(t,a,e)
        self.assertTrue(r["tied_rank_one"])
        self.assertFalse(r["sole_rank_one"])
        e["entries"][2]["actual_points"] = 126
        self.assertEqual(reconcile(t,a,e)["rank"], 2)

    def test_reject_incomplete_duplicate_fake_points_and_post_lock_selection(self):
        t,a,e = self.setup_data()
        for bad, message in [
            ({**e, "entries": e["entries"][:2]}, "Full completed"),
            ({**e, "entries": [e["entries"][0], e["entries"][1], e["entries"][1]]}, "Distinct"),
            ({**e, "target_lineup": {**e["target_lineup"], "captain_id": "p2"}}, "XI and C/VC"),
            ({**e, "entries": [{**e["entries"][0], "actual_points": 500}, *e["entries"][1:]]}, "arithmetic"),
            ({**e, "contest_lock_at": t["recorded_at"]}, "chronology"),
            ({**e, "match_id": "wrong"}, "match"),
        ]:
            with self.subTest(message=message), self.assertRaisesRegex(ValueError, message):
                reconcile(t,a,bad)

    def test_calibration_requires_frozen_exact_field_identity(self):
        t,a,e = self.setup_data()
        t["request"]["contest_field_evidence"] = {
            "target_entry_id": "mine", "entry_ids_sha256": entry_ids_digest(["mine","opp1","opp2"]),
            "observed_at": "2026-01-01T00:59:00Z"}
        t["report"]["rank_estimate"] = {
            "scenario_partition": "AUDIT_ONLY", "expected_entries": 3,
            "field_coverage": "CALLER_ATTESTED_COUNT_MATCH",
            "sole_rank_one_probability": 0.5, "tied_first_probability": 0.125,
            "probabilities": {"top_10": {"probability": .75}, "top_1_percent": {"probability": .25}}}
        r = reconcile(t,a,e)
        self.assertEqual(r["calibration"]["sole_brier"], .25)
        self.assertEqual(r["calibration"]["top_10_brier"], .0625)
        self.assertEqual(r["calibration"]["top_1_percent_brier"], .5625)
        self.assertFalse(r["calibration"]["qualified"])
        e["entries"][2]["entry_id"] = "different"
        mismatched = reconcile(t,a,e)
        self.assertEqual(mismatched["calibration"]["status"], "UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION")
        self.assertNotIn("probability_evaluation", mismatched)

    def test_legacy_records_retain_sole_and_tied_calibration_without_new_bands(self):
        t,a,e = self.setup_data()
        t["request"]["contest_simulation"] = {"spots": 3, "seed": 42}
        t["report"]["modeled_rank_estimate"] = {
            "status": "MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED",
            "contest_spots": 3, "generated_opponent_entries": 2,
            "scenario_partition": "AUDIT_ONLY", "selection_and_audit_fields_independent": True,
            "sole_rank_one_frequency": 0.25, "tied_rank_one_frequency": 0.125}
        r = reconcile(t,a,e)
        self.assertEqual(r["calibration"]["sole_brier"], .5625)
        self.assertEqual(r["calibration"]["tied_brier"], .015625)
        self.assertIsNone(r["calibration"]["top_10_brier"])
        self.assertIsNone(r["calibration"]["top_1_percent_brier"])

    def test_generated_field_can_be_compared_with_real_count_without_fake_ids(self):
        t,a,e=self.setup_data()
        t["request"]["contest_simulation"]={"spots":3,"seed":42}
        t["report"]["modeled_rank_estimate"]={
            "status":"MODELED_FULL_CONTEST_NOT_OBSERVED_OR_CALIBRATED",
            "contest_spots":3,"generated_opponent_entries":2,
            "scenario_partition":"AUDIT_ONLY","selection_and_audit_fields_independent":True,
            "sole_rank_one_frequency":0.25,"tied_rank_one_frequency":0.125,
            "top_10_frequency":.75,"top_1_percent_frequency":.25}
        r=reconcile(t,a,e)
        self.assertEqual(r["calibration"]["status"],"SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION")
        self.assertEqual(r["calibration"]["sole_brier"],.5625)
        self.assertEqual(r["calibration"]["top_10_brier"],.0625)
        self.assertEqual(r["calibration"]["top_1_percent_brier"],.5625)
        self.assertFalse(r["calibration"]["qualified"])
        t["report"]["modeled_rank_estimate"]["contest_spots"]=4
        self.assertEqual(reconcile(t,a,e)["calibration"]["status"],"UNAVAILABLE_NO_MATCHING_FROZEN_FIELD_PREDICTION")


class Hero11AuditTests(unittest.TestCase):
    def test_frozen_identity(self):
        team, analysis, evidence = ContestOutcomeTests().setup_data()
        evidence.update(platform="Hero11", expected_entries=11)
        evidence["entries"].extend(dict(entry_id=str(i), actual_points=130) for i in range(8))
        analysis["report"] = dict(match_date="2026-01-01")
        team["request"].update(contest_id=evidence["contest_id"], objective="top_10",
                               contest_lock_at=evidence["contest_lock_at"],
                               contest_simulation=dict(hero11_match_date="2026-01-01", spots=11))
        self.assertEqual(reconcile(team, analysis, evidence)["rank"], 9)
        for key, value in [("platform","Dream11"), ("contest_id","other"), ("expected_entries",12),
                           ("contest_lock_at","2026-01-01T01:03:00Z")]:
            with self.assertRaises(ValueError):
                reconcile(team, analysis, {**evidence, key:value})

    def test_first_only_by_size_and_missing(self):
        from scripts.hero11_scorecard import scorecard
        def trial(n, match, spots, rank):
            return dict(recorded_at=f"2026-01-01T01:0{n}:00Z", record_id=str(n), match_id=match,
                        rank=rank, report=dict(team_record_id=str(n), contest_id=str(n), expected_entries=spots))
        rows = [trial(2,"a",150000,1), trial(1,"a",150000,11), trial(3,"b",150000,None),
                trial(4,"c",200000,10)]
        small, large = scorecard(rows, lambda d: d["rank"])["by_spots"]
        self.assertEqual((small["registered"], small["missing"], small["top_ten"]), (2,1,0))
        self.assertIsNone(small["observed_rate"])
        self.assertEqual(large["observed_rate"], 1)
        self.assertFalse(large["lower_bound_reaches_90"])
