import io
import json
import unittest

import numpy as np

from gl_engine.intelligence.bbl_gl_joint import optimize_joint
from gl_engine.intelligence.diagnostics import latest_artifact
from gl_engine.intelligence.scenario_reporting import ScenarioAccumulator


class ReleaseWiring(unittest.TestCase):
    def test_dated_evidence_across_pages(self):
        class S3:
            def get_paginator(self, name):
                assert name == "list_objects_v2"
                return self

            def paginate(self, Bucket, Prefix):
                for date in ("20261217", "20261220"):
                    yield {"Contents": [{"Key": Prefix + date + "/drift-evidence.json"}]}
                yield {"Contents": [{"Key": Prefix + "20261221/pca-evidence.json"}]}

            def get_object(self, Bucket, Key):
                return {"Body": io.BytesIO(b'{"status":"OK","features":[]}')}

        self.assertIn("20261220", latest_artifact(S3(), "test-bucket", "drift")["artifact_key"])
        with self.assertRaises(ValueError):
            latest_artifact(S3(), "test-bucket", "calibration")

    def test_scenarios_roundtrip(self):
        a = ScenarioAccumulator()
        a.add([dict(legal_before=0, legal_after=1, runs_before=0, runs_after=1,
                    wickets_before=0, wickets_after=0, outcome="1", batter="A", bowler="B")])
        b = ScenarioAccumulator.from_dict(a.to_dict())
        self.assertEqual(len(b.to_dict()["scenarios"]), 50)
        with self.assertRaises(ValueError):
            ScenarioAccumulator.from_dict(dict(a.to_dict(), registry_digest="bad"))

    def test_joint_research_outputs(self):
        ids = [str(i) for i in range(22)]
        rows = [dict(id=pid, name="Player " + pid, side="A" if i < 11 else "B",
                     role=("WK", "BAT", "AR", "BOWL")[i % 4], eligible=True,
                     ownership=50, captain_ownership=100/22, vice_ownership=100/22,
                     credits=8, source="unit test") for i, pid in enumerate(ids)]
        rules = dict(credit_budget=100, max_per_side=7, captain_multiplier=2, vice_multiplier=1.5,
                     role_limits={"WK":[1,4],"BAT":[1,6],"AR":[1,6],"BOWL":[1,6]},
                     exact_credit_targets=[88], source="unit test")
        x = np.random.default_rng(1).normal(40, 10, (60, 22))
        result = optimize_joint(x, ids, rows, rules, shortlist=3, credit_policy="EXPLICIT",
                                include_hidden_gems=True, portfolio_spots=2000, target_winning_score=600)
        self.assertEqual(len(result["hidden_gems"]["player_metrics"]), 22)
        self.assertIn("elimination_ledger", result)
        self.assertFalse(result["score_tail"]["rank_probability_calibrated"])
        self.assertTrue(result["gl_portfolio"]["teams"])
        strategy = result["gl_strategy"]
        self.assertFalse(strategy["rank_probability_calibrated"])
        self.assertEqual(strategy["rules"], rules)
        self.assertTrue(strategy["portfolio"]["teams"])
        for team in strategy["portfolio"]["teams"]:
            self.assertEqual(team["credits"], 88)
            self.assertEqual(len(set(team["players"])), 11)
            self.assertIn(team["captain_id"], team["players"])
        self.assertIsNone(result["rank_probability"])
        json.dumps(result, allow_nan=False)
        with self.assertRaises(ValueError):
            optimize_joint(x, ids, rows, rules, credit_policy="EXPLICIT", portfolio_spots=True)

    def test_repeated_snapshots_cannot_certify_rank(self):
        from gl_engine.intelligence.hidden_gems import calibrate_contest_v1_1
        snap = dict(player_ownership_sum=1100, predicted_winning_score=500, actual_winning_score=510,
                    players=[dict(predicted_mean=5, p10=0, p90=10, actual_points=v)
                             for v in (2, 3, 4, 6, 12)])
        report = calibrate_contest_v1_1([snap] * 20)
        self.assertTrue(report["coverage_screen_passed"])
        self.assertFalse(report["actual_calibration_established"])
        self.assertFalse(report["full_fantasy_calibrated"])
