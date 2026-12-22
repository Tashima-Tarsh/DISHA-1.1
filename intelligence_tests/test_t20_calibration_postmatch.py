import unittest
import numpy as np
from gl_engine.intelligence.full_match_calibration import calibrate_probabilities, estimate_phase_targets, RateCalibratedDeliveryModel
from gl_engine.intelligence.postmatch_audit import audit_snapshot

class LegalBallCalibrationTests(unittest.TestCase):
    def setUp(self):
        self.p = np.array([.32, .23, .08, .02, .12, .05, .08, .06, .04])
        self.r = np.array([0, 1, 2, 3, 4, 6])
    def moments(self, p):
        legal = p[:7].sum()
        return (p[:6] @ self.r + p[7:].sum()) / legal, p[6]/legal
    def test_exact_legal_moments_and_extra_mass(self):
        for runs, wickets in [(1.8,.05),(.7,.12),(1.2,.08)]:
            out = calibrate_probabilities(self.p, expected_runs=runs, wicket_rate=wickets)
            self.assertTrue(np.all(out >= 0))
            self.assertAlmostEqual(out.sum(), 1)
            np.testing.assert_allclose(out[7:], self.p[7:])
            np.testing.assert_allclose(self.moments(out), (runs,wickets), atol=1e-12)
    def test_fractional_strength_on_legal_moments(self):
        orig = np.asarray(self.moments(self.p))
        out = calibrate_probabilities(self.p, expected_runs=1.8, wicket_rate=.05, strength=.4)
        np.testing.assert_allclose(self.moments(out), orig*.6 + np.array([1.8,.05])*.4)
    def test_invalid_mass_and_strength(self):
        for p in [np.zeros(9), np.full(9,np.nan), np.array([0]*8+[1])]:
            with self.assertRaises(ValueError):
                calibrate_probabilities(p, expected_runs=1.3, wicket_rate=.04)
        with self.assertRaises(ValueError):
            calibrate_probabilities(self.p, expected_runs=1.3, wicket_rate=.04, strength=2)
    def test_degenerate_support_bounds(self):
        p=np.array([.9,0,0,0,0,0,0,.1,0])
        out=calibrate_probabilities(p,expected_runs=2,wicket_rate=.1)
        self.assertAlmostEqual(out.sum(),1)
        self.assertAlmostEqual(self.moments(out)[1],.1)
        self.assertTrue(np.all(out[1:6]==0))
    def test_it20_phase_targets_use_same_unit(self):
        d={"info":{"match_type":"IT20"},"innings":[{"overs":[
            {"over":o,"deliveries":[{"batter":"a","runs":{"batter":1,"extras":0,"total":1}},
            {"batter":"a","runs":{"batter":0,"extras":1,"total":1},"extras":{"wides":1}}]} for o in [0,6,15]]}]}
        targets=estimate_phase_targets([d])
        self.assertEqual(set(targets),{"POWERPLAY","MIDDLE","DEATH"})
        self.assertTrue(all(x["expected_runs"]==2 and x["legal_balls"]==1 for x in targets.values()))

    def test_free_hit_wicket_is_not_a_target_event(self):
        d={"info":{"match_type":"T20"},"innings":[{"overs":[
            {"over":o,"deliveries":[
                {"batter":"a","runs":{"batter":0,"extras":1,"total":1},"extras":{"noballs":1}},
                {"batter":"a","runs":{"batter":0,"extras":0,"total":0},
                 "wickets":[{"kind":"bowled","player_out":"a"}]},
                {"batter":"a","runs":{"batter":0,"extras":0,"total":0}},
            ]} for o in [0,6,15]]}]}
        targets=estimate_phase_targets(iter([d]))
        self.assertEqual(set(targets),{"POWERPLAY","MIDDLE","DEATH"})
        for target in targets.values():
            self.assertEqual(target["legal_balls"],1)
            self.assertEqual(target["wicket_rate"],0)
            self.assertEqual(target["expected_runs"],1)

def fixture():
    ids=[str(i) for i in range(12)]
    players=[{"player_id":p,"platform_role":"AR","post_match_unmultiplied_points":i,
              "pre_match_displayed_points":999} for i,p in enumerate(ids)]
    first=ids[:11];second=ids[1:]
    return {"players":players,"lineups":[
        {"id":"a","players":first,"c":"0","vc":"1","displayed":55.5},
        {"id":"b","players":second,"c":"11","vc":"10","displayed":82}],
        "match_id":"example","contest_lock_at":"2026-01-01T10:00:00Z","result_at":"2026-01-01T15:00:00Z"}

class SnapshotAuditTests(unittest.TestCase):
    def test_generic_gap_and_missing_forecast(self):
        report=audit_snapshot(fixture(),"b")
        row=report["comparisons"]["a"]
        self.assertEqual(row["base_gap"],11)
        self.assertEqual(row["captain_bonus_gap"],11)
        self.assertEqual(row["vice_bonus_gap"],4.5)
        self.assertEqual(row["total_gap"],26.5)
        self.assertEqual(report["forecast_error"]["status"],"NO_MATCHING_FROZEN_PRE_LOCK_FORECAST")
        self.assertFalse(report["eligible_as_pre_match_feature"])
    def test_frozen_forecast_residual_and_late_rejection(self):
        f={"match_id":"example","forecast_id":"f","source_revision":"r","recorded_at":"2026-01-01T09:00:00Z","player_points":{"0":1,"1":3}}
        result=audit_snapshot(fixture(),"b",frozen_forecast=f)
        self.assertEqual(result["forecast_error"]["summary"]["mae"],1.5)
        self.assertEqual(result["forecast_error"]["paired_players"],2)
        f["recorded_at"]="2026-01-01T11:00:00Z"
        with self.assertRaises(ValueError):
            audit_snapshot(fixture(),"b",frozen_forecast=f)
    def test_incomplete_or_contradictory_actual_points_fail(self):
        e=fixture()
        e["players"][0]["post_match_unmultiplied_points"]=None
        with self.assertRaises(ValueError):
            audit_snapshot(e,"b")
        e=fixture()
        e["lineups"][0]["displayed"]=99
        with self.assertRaises(ValueError):
            audit_snapshot(e,"b")
