"""Legacy joint optimizer may expose score-tail evidence but not invented rank."""
from types import SimpleNamespace
import unittest

from gl_engine.gll_optimizer import JointGrandLeagueOptimizer


class LegacyGLLAudit(unittest.TestCase):
    def test_tail_and_credit_cap_without_invented_contest_metrics(self):
        roles=["WK","BAT","BAT","BAT","AR","AR","BOWL","BOWL","BOWL","BAT","BOWL"]
        players={str(i):SimpleNamespace(player_id=str(i),player_name=str(i),role=role,
                 team="A" if i<6 else "B",credits=8.0,fantasy_points_ceiling=50)
                 for i,role in enumerate(roles)}
        match=SimpleNamespace(players=players,data_quality=.8)
        candidate={"player_ids":list(players),"captain_id":"0","vice_captain_id":"1"}
        simulations=[SimpleNamespace(player_stats={pid:{"fantasy_points":float(n+int(pid))} for pid in players})
                     for n in range(1,25)]
        optimizer=JointGrandLeagueOptimizer(seed=42)
        evaluate=lambda cap:optimizer._evaluate_single_lineup(candidate,match,SimpleNamespace(players={}),None,simulations,cap)
        self.assertIsNone(evaluate(84))
        result=evaluate(88)
        self.assertIsNotNone(result)
        self.assertEqual(result.total_credits,88)
        self.assertIsNone(result.sole_rank_one_probability)
        self.assertIsNone(result.duplication_probability)
        self.assertIsNone(result.expected_rank)
        self.assertGreater(result.fantasy_points_p90,result.expected_fantasy_points)
        del simulations[0].player_stats["0"]
        self.assertIsNone(evaluate(88))
