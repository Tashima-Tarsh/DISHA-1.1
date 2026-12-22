"""Synthetic unit fixtures exercise implementation, not real contest accuracy."""
from datetime import datetime, timedelta, timezone
import unittest

from gl_engine.intelligence.contest_cohort_calibration import aggregate
from gl_engine.intelligence.rank_walk_forward import evaluate, _fit, _adjust, validate_cdf

BASE = datetime(2026, 1, 1, tzinfo=timezone.utc)
MODE = "SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"
PROBS = {"rank_1": .1, "top_5": .2, "top_10": .3, "top_1_percent": .1}


def row(match, day, rank, delay=1, platform="Dream11", mode=MODE):
    return {"platform": platform, "mode": mode, "match": match,
            "forecast_at": BASE + timedelta(days=day),
            "result_at": BASE + timedelta(days=day + delay),
            "size": 100, "rank": rank, "probabilities": dict(PROBS)}


def band(rows, name="rank_1"):
    return evaluate(rows)["cohorts"][0]["rank_bands"][name]


def record(r, source="supplied leaderboard"):
    return {"kind": "result", "report": {
        "status": "COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED",
        "result_source": source, "expected_entries": r["size"],
        "observed_entries": r["size"], "selection_and_score_reconciled": True,
        "platform": r["platform"], "contest_id": r["match"] + "-contest", "match_id": r["match"],
        "team_recorded_at": r["forecast_at"].isoformat(),
        "contest_lock_at": (r["forecast_at"] + timedelta(hours=1)).isoformat(),
        "result_at": r["result_at"].isoformat(), "rank": r["rank"],
        "sole_rank_one": r["rank"] == 1, "tied_rank_one": False,
        "calibration": {"status": r["mode"],
            "predicted_sole_probability": r["probabilities"]["rank_1"],
            "predicted_tied_probability": 0.0,
            **{"predicted_" + k + "_probability": r["probabilities"][k]
               for k in ("top_5", "top_10", "top_1_percent")}}}}


class WalkForwardTest(unittest.TestCase):
    def test_empty(self):
        result = aggregate([])
        self.assertEqual(result["qualifying_records"], 0)
        self.assertEqual(result["walk_forward"]["status"], "NO_COMPLETE_QUALIFYING_RANK_FORECASTS")
        self.assertFalse(result["walk_forward"]["actual_contest_rank_calibrated"])

    def test_temporal_holdout(self):
        result = band([row("a", 0, 1), row("b", 2, 90), row("c", 4, 1), row("d", 6, 90)])
        self.assertEqual(result["matches"], 2)
        self.assertEqual(result["event_matches"], 1)
        self.assertEqual(result["status"], "OUT_OF_SAMPLE_DIAGNOSTIC")

    def test_future_labels_not_available(self):
        a = row("a", 0, 1, delay=10)
        b = row("b", 2, 90)
        c = row("c", 4, 1)
        self.assertEqual(band([a, b, c])["matches"], 0)

    def test_same_match_does_not_provide_support(self):
        self.assertEqual(band([row("a", 0, 1), row("a", 0, 90), row("b", 2, 1)])["matches"], 0)

    def test_distinct_platforms_do_not_pool(self):
        result = evaluate([row("a", 0, 1), row("b", 2, 90, platform="Hero11"), row("c", 4, 1)])
        self.assertEqual(len(result["cohorts"]), 2)
        self.assertTrue(all(c["rank_bands"]["rank_1"]["matches"] == 0 for c in result["cohorts"]))

    def test_field_evidence_modes_do_not_pool(self):
        self.assertEqual(band([row("a", 0, 1), row("b", 2, 90, mode="observed"), row("c", 4, 1)])["matches"], 0)

    def test_match_weight(self):
        r = [row("a", 0, 1), row("b", 2, 90), row("c", 4, 1), row("d", 6, 90)]
        base = band(r)
        duplicated = band(r + [r[2]] * 20)
        self.assertEqual(duplicated["matches"], 2)
        self.assertAlmostEqual(base["candidate_brier"], duplicated["candidate_brier"])

    def test_cdf_and_adjustment(self):
        with self.assertRaises(ValueError):
            validate_cdf({**PROBS, "top_5": .05}, 100)
        with self.assertRaises(ValueError):
            validate_cdf(PROBS, 5)
        offset = _fit([[(.1, 1)], [(.1, 0)]])
        self.assertTrue(0 < _adjust(.1, offset) < _adjust(.3, offset) < 1)

    def test_aggregate_rejects_impossible_rank(self):
        with self.assertRaises(ValueError):
            aggregate([record(row("a", 0, 101))])

    def test_synthetic_and_legacy(self):
        invalid = aggregate([record(row("a", 0, 1), source="synthetic fixture")])
        self.assertEqual(invalid["qualifying_records"], 0)
        legacy = record(row("b", 2, 90))
        del legacy["report"]["calibration"]["predicted_top_5_probability"]
        self.assertEqual(aggregate([legacy])["walk_forward"]["complete_forecast_records"], 0)

    def test_real_route_integration_shape(self):
        result = aggregate([record(row("a", 0, 1)), record(row("b", 2, 90)),
                            record(row("c", 4, 1)), record(row("d", 6, 90))])
        self.assertEqual(result["qualifying_records"], 4)
        self.assertEqual(result["walk_forward"]["cohorts"][0]["rank_bands"]["rank_1"]["matches"], 2)
        self.assertFalse(result["qualified"])
        self.assertFalse(result["walk_forward"]["production_model_modified"])


if __name__ == "__main__":
    unittest.main()
