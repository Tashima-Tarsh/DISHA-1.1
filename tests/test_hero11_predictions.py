import unittest
import numpy as np
from gl_engine.intelligence.generated_contest import generate_fields
from gl_engine.intelligence.hero11_predictions import estimate, extreme_profile, artifact


class Predictions(unittest.TestCase):
    def setUp(self):
        self.rows = [dict(id=str(i),name="Unknown "+str(i),eligible=True,role=("WK","BAT","AR","BOWL")[i%4],
                          credits=8,side="AB"[i%2],ownership=None,captain_ownership=None,vice_ownership=None)
                     for i in range(22)]
        self.rows[0].update(name="Glenn Maxwell",ownership=80.)
        self.rules = dict(credit_budget=100,max_per_side=7,role_limits={k:[1,6] for k in ["WK","BAT","AR","BOWL"]})

    def test_predictions_preserve_observations_and_totals(self):
        self.rows[1].update(ownership=0.,captain_ownership=0,vice_ownership=0)
        result = estimate(self.rows)
        self.assertEqual(result["0"]["ownership"],80.)
        self.assertEqual(result["1"]["ownership"],0.)
        self.assertEqual(result["1"]["estimated"],[])
        self.assertGreater(result["0"]["historical_matches"],0)
        self.assertIsNone(self.rows[2]["ownership"])
        for k,s in zip(("ownership","captain_ownership","vice_ownership"),(1100,100,100)):
            self.assertAlmostEqual(sum(p[k] for p in result.values()),s,5)
        for p in result.values():
            self.assertLessEqual(p["captain_ownership"]+p["vice_ownership"],p["ownership"]+1e-6)

    def test_field_uses_estimates_only_when_enabled(self):
        for i,p in enumerate(self.rows):
            p["eligible"] = i < 15
        req = dict(seed=78,spots=1000,hero11_match_date="2026-12-29")
        with self.assertRaises(ValueError):
            generate_fields(self.rows,self.rules,req)
        req["allow_missing_ownership"] = True
        a,b,_,_ = generate_fields(self.rows,self.rules,req)
        fit = a.ownership_assumptions["marginal_fit"]
        self.assertLessEqual(fit["final_fit_mae_pp"],fit["initial_fit_mae_pp"])
        self.assertLessEqual(fit["final_pair_mae_pp"],fit["initial_pair_mae_pp"])
        self.assertTrue((a.captain!=a.vice).all())
        self.assertFalse(np.array_equal(a.codes,b.codes))
        self.assertIsNone(self.rows[2]["ownership"])

    def test_chronological_guard_and_unknown_players(self):
        model = artifact("bbl_extremes")
        self.rows[0]["id"] = next(iter(model["players"]))
        x = np.ones((8,22))
        self.assertIsNone(extreme_profile(self.rows,model["through"],x))
        report = extreme_profile(self.rows,"2099-01-01",x)
        self.assertIsNone(report["players"][1]["event_estimate"])
        self.assertGreater(report["players"][0]["event_estimate"],0)
        self.assertLess(report["validation"]["brier"],report["validation"]["baseline_brier"])
