import unittest

from gl_engine.fixture_store import FixturePlayer
from gl_engine.ownership_engine import optimal_frequencies

class LegacyGLEvidenceTests(unittest.TestCase):
    def test_fixture_cvc_missing_and_zero_are_distinct(self):
        values=dict(name="Synthetic test",role="BAT",credits=8,order=1,bat_hand="RHB",bowl_style="unknown")
        self.assertIsNone(FixturePlayer(**values).captain_percentage)
        self.assertEqual(FixturePlayer(**values,captain_percentage=0,vice_captain_percentage=0).vice_captain_percentage,0)
        with self.assertRaises(ValueError):
            FixturePlayer(**values,projected_points=40)
        record=FixturePlayer(**values,projected_points=-3,floor_score=-20,ceiling_score=8,projection_source="test evidence")
        self.assertEqual(record.projected_points,-3)

    def test_optimal_frequency_includes_exact_cvc_joint_constraints(self):
        try:
            import ortools
        except ImportError:
            self.skipTest("OR-Tools not installed")
        roles=["WK"]+["BAT"]*3+["AR"]*3+["BOWL"]*4
        pool=[{"id":str(i),"role":r,"side":"A" if i<6 else "B","credits":8,"eligible":True} for i,r in enumerate(roles)]
        rules={"source":"synthetic test rules","credit_budget":100,"exact_credit_targets":[88],"role_limits":{"WK":[1,1],"BAT":[3,3],"AR":[3,3],"BOWL":[4,4]},"max_per_side":7,"captain_multiplier":2,"vice_multiplier":1.5}
        result=optimal_frequencies([list(range(-11,0)),list(range(11))],pool,rules)
        self.assertTrue(all(r["optimal_xi_inclusion_prob"]==1 for r in result.values()))
        self.assertEqual(result["10"]["optimal_captain_prob"],1)
        self.assertEqual(result["9"]["optimal_vice_captain_prob"],1)
