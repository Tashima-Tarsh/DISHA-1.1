from copy import deepcopy
import unittest

from scripts.compare_bbl_gl_challengers import make_features, paired_date_bootstrap, STAT


class ChallengerTests(unittest.TestCase):
    def test_no_same_day_feature_leakage(self):
        dates={"a":"2025-12-01","b":"2025-12-02","c":"2025-12-02","d":"2025-12-03"}
        index={k:{"date":v,"venue":"Ground","teams":["A","B"]} for k,v in dates.items()}
        matches={k:[{"player_id":str(i),"team":"A" if i<11 else "B",
                    "actual":float(i),"stats":[float(i)]*len(STAT)}
                    for i in range(22)] for k in dates}
        old=make_features(index,matches)
        changed=deepcopy(matches)
        for r in changed["b"]:
            r["actual"]=1000
            r["stats"]=[1000.]*len(STAT)
        new=make_features(index,changed)
        get=lambda a:{(r["match_id"],r["pid"]):r["x"] for r in a if r["date"]=="2025-12-02"}
        self.assertEqual(get(old),get(new))

    def test_date_cluster_bootstrap_constant_delta(self):
        rows=[{"match_id":str(i),"date":str(i//2),"method":method,"partition":"test","actual_points":value}
              for i in range(8) for method,value in [("winner",110),("prior_mean",100),("prior_recent_upside",105)]]
        result=paired_date_bootstrap(rows,"winner",draws=20)
        self.assertEqual(result["prior_mean"]["paired_mean_delta"],10)
        self.assertEqual(result["prior_mean"]["bootstrap_ci95"],[10,10])
        self.assertEqual(result["prior_mean"]["date_blocks"],4)


if __name__=="__main__":
    unittest.main()
