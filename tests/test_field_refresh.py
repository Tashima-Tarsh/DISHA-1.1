import unittest
import numpy as np
from gl_engine.intelligence.bbl_gl_joint import screening, optimize_joint
from gl_engine.intelligence.rank_walk_forward import evaluate
from gl_engine.intelligence.field_portfolio import choose
from gl_engine.intelligence.generated_contest import generate_fields


class FieldRefresh(unittest.TestCase):
    def setUp(self):
        self.ids = list(map(str, range(22)))
        roles = ["WK","BAT","AR","BOWL"]
        self.rows = [dict(id=j,name=j,side="AB"[i%2],role=roles[i%4],credits=8,
                          eligible=i<14,ownership=50,captain_ownership=None,
                          vice_ownership=None,source="fixture") for i,j in enumerate(self.ids)]
        self.rules = dict(source="fixture",credit_budget=100,max_per_side=7,
                          captain_multiplier=2,vice_multiplier=1.5,
                          role_limits={k:[1,6] for k in roles})

    def test_screening_matches_exhaustive_with_caps(self):
        from unittest.mock import patch
        for i, row in enumerate(self.rows):
            row.update(eligible=i<18, captain_ownership=i, vice_ownership=21-i)
        self.rules.update(max_captain_ownership=12, max_vice_ownership=17)
        samples = np.random.default_rng(14).normal(0,20,(24,22))
        samples[:,0] += 500
        def run():
            return optimize_joint(samples,self.ids,self.rows,self.rules,
                                  credit_policy="EXPLICIT",shortlist=10)
        result = run()
        with patch("gl_engine.intelligence.bbl_gl_joint._pair_ceiling",
                   side_effect=lambda m,*args: np.full(len(m), np.inf)):
            reference = run()
        self.assertGreater(result["screening"].pop("pairs_pruned_by_bound"),0)
        reference["screening"].pop("pairs_pruned_by_bound")
        self.assertEqual(result, reference)

    def test_constant_scores_tie_at_first_even_in_two_seat_field(self):
        for spots in (2, 301):
            result = optimize_joint(np.ones((24,22)),self.ids,self.rows,self.rules,
                allow_missing_ownership=True,credit_policy="EXPLICIT",objective="top_10",
                contest_simulation=dict(spots=spots,seed=8,hero11_match_date="2026-12-29"))
            rank = result["modeled_rank_estimate"]
            self.assertEqual(rank["expected_rank"], 1)
            self.assertEqual(rank["tied_first"], 8)
            self.assertEqual(rank["sole_first"], 0)
            self.assertEqual(rank["top_10"], 8)

    def test_shortlist_and_streaming_match_dense_ranks(self):
        from gl_engine.intelligence.generated_contest import evaluate
        field, _, _, _ = generate_fields(self.rows,self.rules,dict(spots=101,seed=4))
        x = np.random.default_rng(88).integers(-5,80,(9,22))
        dense = field.sorted_scores(x)
        candidates = np.array([dense[:,-1], dense[:,-10], dense[:,0], dense[:,-1]+1])
        ranks, wins = field.shortlist_ranks(x,candidates)
        for scores, rank, win in zip(candidates,ranks,wins):
            ref = evaluate(dense,scores)
            streamed = field.evaluate_scores(x,scores)
            self.assertEqual(rank.mean(),ref["expected_rank"])
            self.assertEqual(win.sum(),ref["sole_first"])
            for key in ref:
                self.assertEqual(streamed[key],ref[key])
        with self.assertRaises(ValueError):
            field.evaluate_scores(dense,candidates[0])

    def test_clone_model_requires_complete_in_range_hero11(self):
        from gl_engine.intelligence.generated_contest import clone_scores
        request = dict(spots=150000,seed=1,hero11_match_date="2026-12-29")
        teams = [(0,0,tuple(range(11)),c,2,None) for c in (0,1)]
        self.assertIsNone(clone_scores(self.rows,teams,request))
        for row in self.rows:
            row.update(captain_ownership=1.,vice_ownership=4.)
        self.rows[1]["captain_ownership"] = 25.
        low, high = clone_scores(self.rows,teams,request)
        self.assertTrue(0 < low < high < 1)
        self.assertIsNone(clone_scores(self.rows,teams,dict(request,spots=100)))
        self.assertIsNone(clone_scores(self.rows,teams,dict(spots=150000,seed=1)))

    def test_portfolio_does_not_count_self_tie_as_sole_win(self):
        scores = np.array([[50.,30.],[50.,0.],[49.,0.]])
        limits = np.array([[10.,5.],[10.,5.]])
        result = choose(scores,np.eye(3),limits,limits,2,0,np.array([.5,.5]))
        self.assertEqual(result["portfolio"],[0,2])

    def test_size(self):
        self.assertGreater(screening(210941,"top_10")[0],screening(100,"top_10")[0])
        self.assertEqual(screening(7,"top_10")[1],7)
        self.assertEqual(screening(210941,"top_003_percent")[1],64)

    def test_choice(self):
        config = dict(spots=301,seed=42,hero11_match_date="2026-12-29")
        a,b,_,_ = generate_fields(self.rows,self.rules,config)
        self.assertEqual(len(a.codes),300)
        self.assertTrue(np.all(a.captain != a.vice))
        self.assertNotEqual(a.codes.tolist(),b.codes.tolist())
        self.assertTrue(0 <= a.ownership_assumptions["duplicate_share_estimate"] <= 1)
        self.assertTrue(a.ownership_assumptions["duplicate_estimate_extrapolated"])
        with self.assertRaises(ValueError):
            generate_fields(self.rows,self.rules,dict(config,hero11_match_date="2026-12-28"))

    def test_joint_scenarios_and_independent_audit(self):
        samples = np.random.default_rng(5).normal(40,20,(60,22))
        def run():
            return optimize_joint(samples,self.ids,self.rows,self.rules,shortlist=8,
                allow_missing_ownership=True,credit_policy="EXPLICIT",objective="top_10",
                contest_simulation=dict(spots=102,seed=8,hero11_match_date="2026-12-29"))
        first = run()
        self.assertGreater(first["screening"]["extra_scenario_candidates"],0)
        samples[40:] = 0
        second = run()
        for k in ("captain","vice_captain","players","screening","cvc_shortlist"):
            self.assertEqual(first[k],second[k])
        self.assertEqual(second["modeled_rank_estimate"]["tied_first"],20)
        self.assertEqual(second["selected_objective"],"top_10")

    def test_pair_diversity(self):
        scores = np.array([[3.,3.],[2.,2.],[1.,1.]])
        limits = np.zeros((2,2))
        picked = choose(scores,np.eye(3),limits,limits,2,0,np.array([.5,.5]),np.array([3,3,5]))
        self.assertEqual(picked["portfolio"],[0,2])

    def test_no_small_field_transfer(self):
        rows = [dict(platform="hero11",mode="observed",match=i,forecast_at=i*2,
                     result_at=i*2+1,size=n,rank=1 if i==0 else 99,
                     probabilities=dict(rank_1=.001,top_5=.005,top_10=.01,top_1_percent=.01))
                for i,n in enumerate([1000,1000,210941])]
        rows[-1]["probabilities"]["top_1_percent"] = .1
        result = evaluate(rows)
        self.assertEqual(len(result["cohorts"]),2)
        self.assertFalse(result["actual_contest_rank_calibrated"])
