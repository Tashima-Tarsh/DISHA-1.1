from copy import deepcopy
import unittest

from scripts.benchmark_bbl_historical_gl import lineup, run


def match(date, scores):
    return {"date":date,"season":"2025/26","points":{str(i):float(p) for i,p in enumerate(scores)}}


def threshold(match):
    x=sorted(match["points"].values(),reverse=True)
    upper=sum(x[:11])+x[0]+.5*x[1]
    return {"maximum":upper,"position100":upper-5}


class RollingBenchmarkTests(unittest.TestCase):
    def test_same_date_outcomes_never_influence_selection(self):
        matches={
            "a":match("2026-01-01",range(22)),
            "b":match("2026-01-02",range(22)),
            "c":match("2026-01-02",range(22)),
            "d":match("2026-01-03",range(22)),
        }
        base,skips=run(matches,{k:threshold(v) for k,v in matches.items()})
        self.assertEqual(skips,["a"])
        other=deepcopy(matches)
        other["b"]["points"]={str(i):float(100-i) for i in range(22)}
        altered,_=run(other,{k:threshold(v) for k,v in other.items()})
        old={(r["match_id"],r["method"]):r for r in base}
        for r in altered:
            if r["date"]=="2026-01-02":
                a=old[r["match_id"],r["method"]]
                self.assertEqual((r["players"],r["captain_id"],r["vice_id"]),
                                 (a["players"],a["captain_id"],a["vice_id"]))
                self.assertEqual(r["earlier_player_match_observations"],22)
            else:self.assertEqual(r["earlier_player_match_observations"],66)

    def test_ties_are_deterministic_and_captains_distinct(self):
        ids={str(i):1 for i in range(22)}
        players,c,v=lineup(ids)
        self.assertEqual(players,sorted(ids)[:11])
        self.assertNotEqual(c,v)

    def test_missing_oracle_fails(self):
        with self.assertRaises(ValueError):
            run({"a":match("2026-01-01",range(22))},{})


if __name__=="__main__":
    unittest.main()
