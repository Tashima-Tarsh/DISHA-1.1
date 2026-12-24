"""Generated-field tests use synthetic player data, never real rank evidence."""
import unittest
import numpy as np

from gl_engine.intelligence.generated_contest import GeneratedField, evaluate, generate_fields
from gl_engine.intelligence.bbl_gl_joint import optimize_joint


def fixture():
    ids=[str(i) for i in range(22)]
    rows=[dict(id=pid,name=pid,side="A" if i<11 else "B",role=("WK","BAT","AR","BOWL")[i%4],
               credits=8.,ownership=50.,captain_ownership=100/22,vice_ownership=100/22,
               eligible=i in (*range(7),*range(11,17)),source="synthetic test")
          for i,pid in enumerate(ids)]
    rules=dict(source="synthetic",credit_budget=100,max_per_side=7,
               role_limits={r:[1,5] for r in ("WK","BAT","AR","BOWL")},
               captain_multiplier=2,vice_multiplier=1.5,exact_credit_targets=[88],
               max_captain_ownership=5)
    return ids,rows,rules


class GeneratedContestTests(unittest.TestCase):
    def test_exact_full_fields_reproducible_legal_and_independent(self):
        _,rows,rules=fixture()
        request={"spots":10000,"seed":42}
        first,second,legal,supported=generate_fields(rows,rules,request)
        repeat,_,_,_=generate_fields(rows,rules,request)
        self.assertEqual(len(first.rosters),9999)
        self.assertEqual(len(second.rosters),9999)
        self.assertTrue(np.array_equal(first.codes,repeat.codes))
        self.assertFalse(np.array_equal(first.codes,second.codes))
        self.assertGreater(legal,0)
        self.assertEqual(legal,supported)
        self.assertTrue(np.all(first.captain!=first.vice))
        for roster,c,v in zip(first.rosters,first.captain,first.vice):
            self.assertEqual(len(set(roster)),11)
            self.assertTrue(all(rows[i]["eligible"] for i in roster))
            self.assertIn(c,roster);self.assertIn(v,roster)
            self.assertLessEqual(sum(rows[i]["credits"] for i in roster),100)
            for side in ("A","B"):
                self.assertLessEqual(sum(rows[i]["side"]==side for i in roster),7)
            for role in rules["role_limits"]:
                self.assertGreaterEqual(sum(rows[i]["role"]==role for i in roster),1)
        self.assertEqual(first.summary(rows)["duplicate_opponent_entries"],9999-first.unique_entries)

    def test_competition_ranking_and_duplicates(self):
        roster=np.array([list(range(11)),list(range(11))],dtype=np.int16)
        field=GeneratedField(roster,np.array([0,0]),np.array([1,1]),11)
        self.assertEqual(field.duplicate_count(tuple(range(11)),0,1),2)
        distribution=field.sorted_scores(np.ones((2,11)))
        tied=evaluate(distribution,np.array([12.5,12.5]))
        self.assertEqual(tied["tied_first"],2)
        self.assertEqual(tied["sole_first"],0)
        self.assertEqual(evaluate(distribution,np.array([13.,11.]))["expected_rank"],2)

    def test_rank_one_through_five_boundary(self):
        distribution=np.tile(np.arange(1.,11.),(4,1))
        result=evaluate(distribution,np.array([11.,7.,6.,5.]))
        self.assertEqual(result["sole_first"],1)
        self.assertEqual(result["top_5"],3)  # competition ranks 1,4,5,6
        self.assertEqual(result["top_10"],4)

    def test_joint_gl_uses_generated_field_for_selection_and_independent_audit(self):
        ids,rows,rules=fixture()
        draws=np.random.default_rng(5).normal(35,10,(24,22))
        r=optimize_joint(draws,ids,rows,rules,shortlist=10,credit_policy="EXPLICIT",
                         contest_simulation={"spots":1000,"seed":7})
        f=r["modeled_rank_estimate"]
        self.assertEqual(f["generated_opponent_entries"],999)
        self.assertEqual(f["contest_spots"],1000)
        self.assertEqual(f["scenarios"],8)
        self.assertTrue(f["selection_and_audit_fields_independent"])
        self.assertTrue(r["constraints_verified"])
        self.assertIsNone(r["rank_probability"])
        self.assertFalse(f["guaranteed_rank_one"])
        self.assertIn("shortlist ranked",r["objective"])
        self.assertIn("top-5",r["objective"])
        self.assertEqual(f["top_5_frequency"],f["top_5"]/f["scenarios"])
        self.assertLessEqual(f["first_including_ties"],f["top_5"])
        self.assertLessEqual(f["top_5"],f["top_10"])

    def test_missing_cvc_uses_neutral_synthetic_prior_not_observed_zero(self):
        _, rows, rules = fixture()
        for row in rows:
            row["captain_ownership"] = None
            row["vice_ownership"] = None
        first, second, legal, supported = generate_fields(rows, rules, {"spots": 100, "seed": 42})
        self.assertEqual(len(first.rosters), 99)
        self.assertTrue(np.all(first.captain != first.vice))
        result = __import__('gl_engine.intelligence.generated_contest', fromlist=['report']).report(
            first, first.sorted_scores(np.ones((3, 22))), np.ones(3), list(range(11)), 0, 1, rows,
            {"spots": 100, "seed": 42}, legal, supported)
        self.assertEqual(result["evidence_class"], "SYNTHETIC_NOT_OBSERVED_CONTEST_EVIDENCE")
        self.assertIn("Neutral synthetic", result["cvc_missing_data_policy"])
        self.assertFalse(result["rank_probability_calibrated"])

    def test_observed_ownership_is_still_required(self):
        _, rows, rules = fixture()
        rows[0]["ownership"] = None
        with self.assertRaisesRegex(ValueError, "selection percentages"):
            generate_fields(rows, rules, {"spots": 10, "seed": 0})

    def test_no_user_only_caps_on_opponents_and_missing_evidence_rejected(self):
        _,rows,rules=fixture()
        rules["exact_credit_targets"]=[82.5]
        rules["max_captain_ownership"]=0
        f,_,_,_=generate_fields(rows,rules,{"spots":10,"seed":0})
        self.assertEqual(len(f.rosters),9) # 88 credits and C ownership over user cap
        rows[0]["ownership"]=None
        with self.assertRaisesRegex(ValueError,"selection percentages"):
            generate_fields(rows,rules,{"spots":10,"seed":0})
        with self.assertRaisesRegex(ValueError,"spots"):
            generate_fields(rows,rules,{"spots":10000001,"seed":0})


    def test_high_player_indices_do_not_overflow_duplicate_encoding(self):
        # NumPy 1.x may promote a scalar 1 to the array's int16 dtype.
        # Players 16+ must remain distinguishable in the lineup bitmask.
        roster=np.array([list(range(10))+[16],list(range(10))+[17],
                         list(range(10))+[16]],dtype=np.int16)
        f=GeneratedField(roster,np.array([0,0,0]),np.array([1,1,1]),22)
        self.assertEqual(f.unique_xis,2)
        self.assertEqual(f.unique_entries,2)
        self.assertEqual(f.duplicate_count(tuple(roster[0]),0,1),2)
        self.assertEqual(f.duplicate_count(tuple(roster[1]),0,1),1)



def test_reject_misaligned_empty_and_invalid_scenario_fields():
    for distribution, scores in (
        ([[1, 2]], [1, 2]),
        ([], []),
        ([[1, 2], [3]], [1, 2]),
        ([[2, 1]], [1]),
        ([[1, float("nan")]], [1]),
    ):
        with __import__("unittest").TestCase().assertRaises(ValueError):
            evaluate(distribution, scores)
