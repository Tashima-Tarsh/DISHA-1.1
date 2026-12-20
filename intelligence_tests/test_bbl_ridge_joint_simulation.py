import unittest
import numpy as np

from scripts.compare_bbl_ridge_joint_simulation import shifted, joint_tail, matchup_scores


class RidgeJointTests(unittest.TestCase):
    def test_marginal_shift_preserves_joint_residuals(self):
        rng=np.random.default_rng(14)
        x=rng.normal(size=(64,22))
        target=np.arange(22.)
        z=shifted(x,target,1.)
        np.testing.assert_allclose(z.mean(axis=0),target,atol=1e-12)
        np.testing.assert_allclose(np.cov(z,rowvar=False),np.cov(x,rowvar=False))

    def test_joint_tail_returns_valid_distinct_cvc(self):
        ids=[str(i) for i in range(22)]
        x=np.random.default_rng(14).normal(40,10,size=(64,22))
        w=joint_tail(x,ids,x.mean(axis=0))
        self.assertEqual(int((w>0).sum()),11)
        self.assertEqual(int((w==2).sum()),1)
        self.assertEqual(int((w==1.5).sum()),1)

    def test_inconsistent_targets_are_excluded(self):
        ids=[str(i) for i in range(22)]
        actual=dict.fromkeys(ids,10.)
        wrong=dict(actual);wrong[ids[0]]=11.
        report={"schema_version":"disha.bbl.full-match-validation.v1","cohort":"FROZEN_80_MATCH_DEVELOPMENT",
                "promotion":False,"trajectories_per_match":25,"analyses":[
                    {"match_id":"m","player_ids":ids,"samples":np.ones((25,22)).tolist(),"actual_fantasy":wrong}]}
        rows,excluded=matchup_scores(report,{"m":{"date":"2026-01-01","points":actual}},{"m":{"1":125,"100":125}},{"m":actual})
        self.assertEqual(rows,[])
        self.assertEqual(excluded,[{"match_id":"m","reason":"SCORE_TARGET_OR_IDENTITY_MISMATCH"}])


if __name__=="__main__":
    unittest.main()
