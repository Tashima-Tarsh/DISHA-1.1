"""Regression coverage for the repair of PR #205-era audit defects."""
import json
import unittest
import numpy as np

from gl_engine.models import Player, Lineup
from gl_engine.field_simulator import SyntheticFieldSimulator
from gl_engine.intelligence.diagnostics import clear_cache, load_artifact
from gl_engine.intelligence.contest_rank import estimate_rank, calibration
from gl_engine.intelligence.scenario_simulator import MatchScenarioSimulator
from gl_engine.intelligence.cascading_opportunities import CascadingOpportunities
from gl_engine.intelligence.pipeline_integration import IntegratedIntelligencePipeline


def players():
    return [Player(id=f"p{i}", name=f"P{i}", team="A" if i<11 else "B",
                   role=("WK","BAT","AR","BOWL")[i%4], credits=8,
                   batting_style="RHB", batting_order_projected=5,
                   projected_points=35+i, floor_score=5, ceiling_score=85,
                   projected_ownership=50, captain_percentage=4,
                   vice_captain_percentage=4) for i in range(22)]


def lineup(pool):
    selected=pool[:6]+pool[11:16]
    return Lineup(team_name="test", scenario_tag="test", players=selected,
                  captain=selected[0], vice_captain=selected[1], total_credits=88,
                  projected_points=300, simulated_ceiling=400,
                  total_ownership_sum=550, differential_count=0,
                  team_balance={"A":6,"B":5}, gl_rank_potential="test",
                  tactical_rationale="structural test")


class AuditRegressions(unittest.TestCase):
    def test_exact_requested_size_and_legal_opponents(self):
        pool=players()
        simulator=SyntheticFieldSimulator(pool,field_size=8)
        entries=simulator._generate_synthetic_opponent_field(1200)
        self.assertEqual(len(entries),7)
        by={p.id:p for p in pool}
        for entry in entries:
            roster=[by[pid] for pid in entry["player_ids"]]
            self.assertEqual(len(set(entry["player_ids"])),11)
            self.assertEqual(set(p.role for p in roster),{"WK","BAT","AR","BOWL"})
            self.assertTrue(all(1<=sum(p.team==t for p in roster)<=7 for t in ("A","B")))
            self.assertNotEqual(entry["c_id"],entry["vc_id"])
        outputs=simulator.simulate_contest_distribution([lineup(pool),lineup(pool)],24)
        self.assertEqual(outputs[0],outputs[1])
        self.assertEqual(outputs[0]["contest_spots"],8)
        self.assertEqual(outputs[0]["simulated_spots_evaluated"],8)
        self.assertIsNone(outputs[0]["projected_field_duplicates"])
        self.assertEqual(outputs[0]["simulation_engine"],"INDEPENDENT_NORMAL_MONTE_CARLO")

    def test_source_cvc_zero_differs_from_missing(self):
        pool=players()
        raw=pool[0].model_dump()
        del raw["captain_percentage"]
        self.assertIsNone(Player(**raw).captain_percentage)
        self.assertEqual(Player(**{**raw,"captain_percentage":0}).captain_percentage,0)
        with self.assertRaises(ValueError):
            Player(**{**raw,"captain_percentage":101})

    def test_no_cvc_evidence_means_no_rank_metrics(self):
        pool=players()
        pool[0].vice_captain_percentage=None
        result=SyntheticFieldSimulator(pool,field_size=110000).simulate_contest_distribution([lineup(pool)],24)[0]
        self.assertEqual(result["contest_spots"],110000)
        self.assertEqual(result["simulated_spots_evaluated"],0)
        self.assertIsNone(result["p_top_0_1_pct"])
        self.assertIsNone(result["sample_duplicate_count"])
        self.assertGreater(result["expected_points"],0)

    def test_sample_cap_not_full_field(self):
        pool=players()
        result=SyntheticFieldSimulator(pool,field_size=320000).simulate_contest_distribution([lineup(pool)],24)[0]
        self.assertEqual(result["contest_spots"],320000)
        self.assertTrue(1<result["simulated_spots_evaluated"]<=1201)
        self.assertEqual(result["competing_opponents_simulated"]+1,result["simulated_spots_evaluated"])

    def test_cache_cannot_bypass_kind_validation(self):
        clear_cache()
        document={"status":"test","features":[]}
        class S3:
            def get_object(self,**kw):
                import io
                return {"Body":io.BytesIO(json.dumps(document).encode())}
        load_artifact(S3(),"bucket","gl_research/test.json","drift",now=1)
        with self.assertRaises(ValueError):
            load_artifact(S3(),"bucket","gl_research/test.json","pca",now=2)

    def test_rank_field_count_and_disjoint_probability(self):
        ids=[str(i) for i in range(22)]
        x=np.tile(np.arange(22,dtype=float),(24,1))
        time="2026-12-18T09:00:00Z"
        entries=[dict(entry_id="mine",player_ids=ids[:11],captain_id="0",vice_captain_id="1",mine=True,observed_at=time),
                 dict(entry_id="other",player_ids=ids[11:],captain_id="11",vice_captain_id="12",mine=False,observed_at=time)]
        kw=dict(forecast_cutoff="2026-12-18T10:00:00Z",field_observed_at=time,source="test")
        self.assertEqual(estimate_rank(x,ids,entries,**kw)["field_coverage"],"SUPPLIED_SUBSET_COMPLETENESS_UNKNOWN")
        with self.assertRaises(ValueError):
            estimate_rank(x,ids,entries,expected_entries=320000,**kw)
        self.assertEqual(estimate_rank(x,ids,entries,expected_entries=2,**kw)["field_coverage"],"CALLER_ATTESTED_COUNT_MATCH")
        row=dict(forecast_id="test",forecast_sha256="a"*64,forecast_cutoff=kw["forecast_cutoff"],
                 field_observed_at=time,result_observed_at="2026-12-18T20:00:00Z",
                 predicted_sole_probability=.8,predicted_tied_probability=.1,actual_score=1,
                 opponent_actual_scores=[0],result_source="test")
        self.assertEqual(calibration([row])["observed_sole_rank_one_rate"],1)
        with self.assertRaises(ValueError):
            calibration([{**row,"predicted_tied_probability":.8}])

    def test_old_demo_paths_fail_closed(self):
        for cls in (MatchScenarioSimulator,CascadingOpportunities,IntegratedIntelligencePipeline):
            with self.assertRaisesRegex(RuntimeError,"Legacy demo retired"):
                cls()


if __name__=="__main__":
    unittest.main()
