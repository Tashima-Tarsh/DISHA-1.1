"""Hermetic integration tests for the synthetic scenario CLI fixtures."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "intelligence_tests" / "fixtures" / "production_workflow"
PLAYERS = FIXTURE / "players.json"
REPORT = FIXTURE / "report.json"


@unittest.skipUnless(PLAYERS.exists() and REPORT.exists() and (FIXTURE / "samples.json").exists(),
                     "Checked-in synthetic CLI fixtures unavailable")
class ProductionWorkflowCliTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="disha-production-workflow-cli-")
        self.output_dir = Path(self.temp.name)
        self.samples = self.output_dir / "samples.npy"
        import numpy as np
        np.save(self.samples, np.array(json.loads((FIXTURE / "samples.json").read_text())))

    def tearDown(self):
        self.temp.cleanup()

    def command(self, output, players=PLAYERS, report=REPORT):
        return [
            sys.executable, str(ROOT / "scripts" / "evaluate_production_workflow.py"),
            "--players", str(players), "--report", str(report), "--samples", str(self.samples),
            "--minimum-credits", "82", "--maximum-credits", "83.5", "--output", str(output),
        ]

    def run_cli(self, output, players=PLAYERS, report=REPORT):
        env = dict(os.environ, PYTHONPATH=str(ROOT))
        return subprocess.run(self.command(output, players, report), cwd=ROOT, env=env,
                              capture_output=True, text=True, timeout=180)

    def test_scenario_reproducibility_omissions_hashes_and_overwrite(self):
        output = self.output_dir / "forecast.json"
        first = self.run_cli(output)
        self.assertEqual(first.returncode, 0, first.stderr)
        raw = output.read_bytes()
        result = json.loads(raw)
        candidate = result["candidates"][0]
        self.assertEqual(candidate["credits"], "83.5")
        self.assertEqual(len(result["eligible_player_ids"]), 14)
        self.assertEqual(set(result["provenance"]["omitted_player_ids"]),
                         set(result["eligible_player_ids"]) - set(candidate["player_ids"]))
        self.assertEqual(set(result["provenance"]["scenario_omitted_player_ids"]),
                         {p["id"] for p in result["player_summaries"]} - set(candidate["player_ids"]))
        self.assertEqual(len(result["provenance"]["omitted_player_ids"]), 3)
        self.assertEqual(result["provenance"]["rules"]["maximum_credits"], "83.5")
        for name, path in [("players", PLAYERS), ("report", REPORT), ("samples", self.samples)]:
            self.assertEqual(result["provenance"]["input_sha256"][name], hashlib.sha256(path.read_bytes()).hexdigest())
        self.assertEqual(result["provenance"]["workflow_revision"],
                         subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
        self.assertIn("p22", result["cold_start_ids"])
        self.assertIn("p22", result["provenance"]["omitted_player_ids"])
        self.assertNotIn("p22", result["provenance"]["scenario_omitted_player_ids"])
        self.assertEqual(result["provenance"]["optimizer_status"], "OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY")
        self.assertFalse(result["actual_contest_rank_calibrated"])
        self.assertFalse(result["guaranteed_rank_one"])
        repeat = self.output_dir / "repeat.json"
        second = self.run_cli(repeat)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(repeat.read_bytes(), raw)
        third = self.run_cli(output)
        self.assertNotEqual(third.returncode, 0)
        self.assertIn("Refuse to overwrite", third.stderr)

    def test_source_side_mismatch_is_rejected(self):
        changed = json.loads(PLAYERS.read_text())
        changed["players"][0]["side"] = "SL"
        path = self.output_dir / "mismatch.json"
        path.write_text(json.dumps(changed))
        output = self.output_dir / "output.json"
        result = self.run_cli(output, players=path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("source side contradicts", result.stderr)
        self.assertFalse(output.exists())

    def test_invalid_report_is_not_normalized_into_research(self):
        changed = json.loads(REPORT.read_text())
        changed["status"] = "UNVERIFIED"
        changed["research_only"] = False
        path = self.output_dir / "invalid.json"
        path.write_text(json.dumps(changed))
        output = self.output_dir / "output.json"
        result = self.run_cli(output, report=path)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Verified pre-toss scenario report", result.stderr)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
