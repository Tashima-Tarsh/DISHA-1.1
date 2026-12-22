"""Production workflow contract tests; no future contest accuracy is asserted."""
import unittest
from decimal import Decimal

from gl_engine.intelligence import production_workflow as workflow


PLAYERS = [
    {"id": "a", "name": "A", "side": "IND", "role": "WK", "credits": "6.5", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "b", "name": "B", "side": "IND", "role": "BAT", "credits": "9", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "c", "name": "C", "side": "IND", "role": "BAT", "credits": "8", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "d", "name": "D", "side": "IND", "role": "AR", "credits": "8.5", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "e", "name": "E", "side": "IND", "role": "AR", "credits": "7", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "f", "name": "F", "side": "IND", "role": "AR", "credits": "7.5", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "g", "name": "G", "side": "IND", "role": "BOWL", "credits": "7", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "h", "name": "H", "side": "SL", "role": "BOWL", "credits": "7", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "i", "name": "I", "side": "SL", "role": "BAT", "credits": "8", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "j", "name": "J", "side": "SL", "role": "WK", "credits": "8", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "k", "name": "K", "side": "SL", "role": "BOWL", "credits": "7", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
    {"id": "l", "name": "L", "side": "SL", "role": "BOWL", "credits": "7", "eligible": True, "evidence_status": "SCORECARD", "source": "fixture"},
]
RULES = {
    "source": "caller-clarified IND-SL credit interval",
    "minimum_credits": "82",
    "maximum_credits": "83.5",
    "max_per_side": 7,
    "role_limits": {"WK": [1, 8], "BAT": [1, 8], "AR": [1, 8], "BOWL": [1, 8]},
    "captain_multiplier": "2",
    "vice_multiplier": "1.5",
}
CANDIDATE = {"player_ids": list("abcdefghijk"), "captain_id": "j", "vice_captain_id": "e"}


class ProductionWorkflowTests(unittest.TestCase):
    def test_actual_ind_sl_overbudget_candidate_is_rejected(self):
        candidate = dict(CANDIDATE)
        result = workflow.validate_candidate(candidate, players=PLAYERS, rules=RULES)
        self.assertEqual(result["credits"], "83.5")
        # The previously recommended 89.5 team must not pass simply by relabeling it.
        changed = dict(CANDIDATE)
        more_expensive = [dict(p) for p in PLAYERS]
        more_expensive[0]["credits"] = "12.5"
        with self.assertRaisesRegex(ValueError, "credit interval"):
            workflow.validate_candidate(changed, players=more_expensive, rules=RULES)

    def test_duplicate_noneligible_unknown_and_cvc_are_rejected(self):
        cases = []
        cases.append(dict(CANDIDATE, player_ids=["a"] * 11))
        cases.append(dict(CANDIDATE, player_ids=[*"abcdefghij", "unknown"]))
        cases.append(dict(CANDIDATE, captain_id="j", vice_captain_id="j"))
        for candidate in cases:
            with self.subTest(candidate=candidate), self.assertRaises(ValueError):
                workflow.validate_candidate(candidate, players=PLAYERS, rules=RULES)
        unavailable = [dict(p) for p in PLAYERS]
        unavailable[1]["eligible"] = False
        with self.assertRaisesRegex(ValueError, "eligible"):
            workflow.validate_candidate(CANDIDATE, players=unavailable, rules=RULES)

    def test_rules_require_explicit_finite_interval_and_role_limits(self):
        for minimum, maximum in [("NaN", "83.5"), ("83.5", "82"), ("82", "Infinity")]:
            with self.subTest(minimum=minimum, maximum=maximum), self.assertRaises(ValueError):
                workflow.validate_rules(dict(RULES, minimum_credits=minimum, maximum_credits=maximum))
        with self.assertRaises(ValueError):
            workflow.validate_rules(dict(RULES, max_per_side=5))
        with self.assertRaises(ValueError):
            workflow.validate_rules(dict(RULES, captain_multiplier="1"))

    def test_pretoss_is_conditional_not_confirmed(self):
        result = workflow.evaluate_forecast_input(players=PLAYERS, rules=RULES, final_participants=None)
        self.assertEqual(result["status"], "CONDITIONAL_SQUAD_FORECAST")
        self.assertFalse(result["confirmed_participants"])
        self.assertTrue(result["actual_contest_rank_calibrated"] is False)
        self.assertEqual(result["cold_start_ids"], [])

    def test_final_participants_cannot_select_omitted_player(self):
        unavailable = [dict(p) for p in PLAYERS]
        unavailable[2]["eligible"] = False
        final = [p["id"] for p in unavailable if p["eligible"]]
        result = workflow.evaluate_forecast_input(players=unavailable, rules=RULES, final_participants=final)
        self.assertEqual(result["status"], "READY_FOR_CONDITIONAL_LINEUP")
        with self.assertRaisesRegex(ValueError, "final participants"):
            workflow.validate_candidate(CANDIDATE, players=PLAYERS, rules=RULES, final_participants=list("abcdefghik"))

    def test_final_participants_require_complete_eligible_pool(self):
        with self.assertRaisesRegex(ValueError, "A complete final participant pool"):
            workflow.evaluate_forecast_input(players=PLAYERS, rules=RULES, final_participants=list("abcdefghijk"))
        unavailable = [dict(p) for p in PLAYERS]
        unavailable[0]["eligible"] = False
        result = workflow.evaluate_forecast_input(players=unavailable, rules=RULES, final_participants=[p["id"] for p in unavailable if p["eligible"]])
        self.assertEqual(result["status"], "READY_FOR_CONDITIONAL_LINEUP")
        self.assertEqual(result["eligible_player_ids"], [p["id"] for p in unavailable if p["eligible"]])

    def test_withdrawn_players_are_not_eligible(self):
        players = [dict(p) for p in PLAYERS]
        players[0]["withdrawn"] = True
        result = workflow.evaluate_forecast_input(players=players, rules=RULES, final_participants=None)
        self.assertNotIn("a", result["eligible_player_ids"])
        with self.assertRaisesRegex(ValueError, "eligible"):
            workflow.validate_candidate(CANDIDATE, players=players, rules=RULES)

    def test_exact_cold_start_status_is_preserved(self):
        players = [dict(p) for p in PLAYERS]
        players[0]["evidence_status"] = "PROVIDER_ONLY_COLD_START_NO_HISTORICAL_ID"
        result = workflow.evaluate_forecast_input(players=players, rules=RULES, final_participants=None)
        self.assertEqual(result["cold_start_ids"], ["a"])
        self.assertIn("a", result["uncertain_player_ids"])

    def test_report_rejects_unvalidated_candidate_and_missing_provenance(self):
        readiness = workflow.evaluate_forecast_input(players=PLAYERS, rules=RULES, final_participants=None)
        with self.assertRaisesRegex(ValueError, "validated candidate"):
            workflow.build_forecast_report(
                readiness=readiness,
                candidates=[dict(CANDIDATE, player_ids=["a"] * 11)],
                player_summaries=[{"id": p["id"], "mean": 10} for p in PLAYERS],
                provenance={"model": "fixture", "rules": RULES},
            )
        with self.assertRaisesRegex(ValueError, "rules"):
            workflow.build_forecast_report(
                readiness=readiness,
                candidates=[workflow.validate_candidate(CANDIDATE, players=PLAYERS, rules=RULES)],
                player_summaries=[{"id": p["id"], "mean": 10} for p in PLAYERS],
                provenance={"model": "fixture"},
            )

    def test_report_rejects_forged_candidate_metadata(self):
        readiness = workflow.evaluate_forecast_input(players=PLAYERS, rules=RULES, final_participants=None)
        valid = workflow.validate_candidate(CANDIDATE, players=PLAYERS, rules=RULES)
        forged = {**valid, "credits": "0.1", "side_counts": {}, "role_counts": {}, "conditional": False}
        with self.assertRaisesRegex(ValueError, "Candidate metadata"):
            workflow.build_forecast_report(
                readiness=readiness, candidates=[forged],
                player_summaries=[{"id": p["id"], "mean": 10} for p in PLAYERS],
                provenance={"model": "fixture", "rules": RULES},
            )
        unknown = {**valid, "player_ids": [*"abcdefghij", "unknown"]}
        with self.assertRaisesRegex(ValueError, "Candidate metadata"):
            workflow.build_forecast_report(
                readiness=readiness, candidates=[unknown],
                player_summaries=[{"id": p["id"], "mean": 10} for p in PLAYERS],
                provenance={"model": "fixture", "rules": RULES},
            )

    def test_report_rejects_self_consistent_rule_violation(self):
        readiness = workflow.evaluate_forecast_input(players=PLAYERS, rules=RULES, final_participants=None)
        valid = workflow.validate_candidate(CANDIDATE, players=PLAYERS, rules=RULES)
        illegal = {**valid, "player_evidence": {
            pid: {**evidence, "side": "IND", "role": "BAT"}
            for pid, evidence in valid["player_evidence"].items()
        }, "side_counts": {"IND": 11}, "role_counts": {"WK": 0, "BAT": 11, "AR": 0, "BOWL": 0}}
        with self.assertRaisesRegex(ValueError, "per-side limit|role limit"):
            workflow.build_forecast_report(
                readiness=readiness, candidates=[illegal],
                player_summaries=[{"id": p["id"], "mean": 10} for p in PLAYERS],
                provenance={"model": "fixture", "rules": RULES},
            )

    def test_report_rejects_incomplete_final_pool_even_when_metadata_agrees(self):
        readiness = workflow.evaluate_forecast_input(players=PLAYERS, rules=RULES, final_participants=None)
        candidate = workflow.validate_candidate(CANDIDATE, players=PLAYERS, rules=RULES)
        readiness.update(status="READY_FOR_CONDITIONAL_LINEUP", confirmed_participants=True,
                         final_participant_ids=list("abcdefghijk"))
        candidate.update(forecast_status="READY_FOR_CONDITIONAL_LINEUP", conditional=False,
                         final_participant_ids=list("abcdefghijk"))
        with self.assertRaisesRegex(ValueError, "complete final participant pool"):
            workflow.build_forecast_report(
                readiness=readiness, candidates=[candidate],
                player_summaries=[{"id": p["id"], "mean": 10} for p in PLAYERS],
                provenance={"model": "fixture", "rules": RULES},
            )

    def test_candidate_requires_same_complete_final_pool_as_readiness(self):
        with self.assertRaisesRegex(ValueError, "complete final participant pool"):
            workflow.validate_candidate(
                CANDIDATE, players=PLAYERS, rules=RULES,
                final_participants=list("abcdefghijk"),
            )
        eligible = [p["id"] for p in PLAYERS if p["eligible"]]
        result = workflow.validate_candidate(
            CANDIDATE, players=PLAYERS, rules=RULES,
            final_participants=eligible,
        )
        self.assertFalse(result["conditional"])
        self.assertEqual(result["final_participant_ids"], eligible)

    def test_cold_start_and_omission_reporting(self):
        players = [dict(p) for p in PLAYERS]
        players[0]["evidence_status"] = "PROVIDER_ONLY_COLD_START"
        players[1]["model_covered"] = False
        result = workflow.evaluate_forecast_input(players=players, rules=RULES, final_participants=None)
        self.assertEqual(result["cold_start_ids"], ["a", "b"])
        report = workflow.build_forecast_report(
            readiness=result,
            candidates=[workflow.validate_candidate(CANDIDATE, players=players, rules=RULES)],
            player_summaries=[{"id": p["id"], "mean": 10, "p50": 8, "p90": 30, "p95": 40} for p in PLAYERS],
            provenance={"model": "fixture-model", "scenarios": 2, "rules": RULES},
        )
        self.assertEqual(report["engine_status"], "ENGINE_OPERATIONAL")
        self.assertEqual(report["forecast_status"], "CONDITIONAL_SQUAD_FORECAST")
        self.assertEqual(report["cold_start_ids"], ["a", "b"])
        self.assertIn("b", report["uncertain_player_ids"])
        self.assertFalse(report["actual_contest_rank_calibrated"])
        self.assertFalse(report["guaranteed_rank_one"])
        self.assertEqual(report["provenance"]["scenarios"], 2)
        self.assertEqual(report["candidates"][0]["captain_id"], "j")
        self.assertEqual(report["provenance"]["rules"]["minimum_credits"], "82")

    def test_exact_multiplier_arithmetic(self):
        points = {pid: Decimal("10") for pid in CANDIDATE["player_ids"]}
        self.assertEqual(workflow.lineup_points(CANDIDATE, points), Decimal("125"))
        points["j"] = Decimal("20")
        self.assertEqual(workflow.lineup_points(CANDIDATE, points), Decimal("145"))

    def test_modeled_rank_is_never_observed(self):
        report = workflow.modeled_rank_summary(
            sole_first=2, top_5=4, scenarios=10,
            field_model="synthetic conditional ownership",
        )
        self.assertEqual(report["sole_rank_one_frequency"], "0.2")
        self.assertEqual(report["top_5_frequency"], "0.4")
        self.assertEqual(report["status"], "MODELED_CONTEST_NOT_OBSERVED_OR_CALIBRATED")
        self.assertFalse(report["rank_probability_calibrated"])


if __name__ == "__main__":
    unittest.main()
