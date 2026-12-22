"""Deterministic integration tests for the saved IND-SL scenario CLI."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = Path("/tmp/opencode/ind-sl-rank1-forecast")
PLAYERS = FIXTURE / "scenario-players.json"
REPORT = FIXTURE / "forecast-alternate-ind-first-v1/report.json"
SAMPLES = FIXTURE / "forecast-alternate-ind-first-v1/samples-rajkot.npy"


@unittest.skipUnless(PLAYERS.exists() and REPORT.exists() and SAMPLES.exists(),
                     "Saved IND-SL scenario artifacts unavailable")
class ProductionWorkflowCliTests(unittest.TestCase):
    def command(self, output, players=PLAYERS, report=REPORT):
        return [
            sys.executable, str(ROOT / "scripts/evaluate_production_workflow.py"),
            "--players", str(players), "--report", str(report), "--samples", str(SAMPLES),
            "--minimum-credits", "82", "--maximum-credits", "83.5", "--output", str(output),
        ]

    def test_scenario_reproducibility_omissions_hashes_and_overwrite(self):
        output = Path("/tmp/opencode/production-workflow-cli-test-output.json")
        output.unlink(missing_ok=True)
        first = subprocess.run(self.command(output), cwd=ROOT, env={"PYTHONPATH": str(ROOT)},
                               capture_output=True, text=True, timeout=180)
        self.assertEqual(first.returncode, 0, first.stderr)
        raw = output.read_bytes()
        result = json.loads(raw)
        candidate = result["candidates"][0]
        self.assertEqual(candidate["credits"], "83.0")
        self.assertEqual(len(result["eligible_player_ids"]), 30)
        self.assertEqual(set(result["provenance"]["omitted_player_ids"]),
                         set(result["eligible_player_ids"]) - set(candidate["player_ids"]))
        self.assertEqual(set(result["provenance"]["scenario_omitted_player_ids"]),
                         {p["id"] for p in result["player_summaries"]} - set(candidate["player_ids"]))
        self.assertEqual(len(result["provenance"]["omitted_player_ids"]), 19)
        self.assertEqual(result["provenance"]["rules"]["maximum_credits"], "83.5")
        self.assertEqual(result["provenance"]["input_sha256"]["players"],
                         hashlib.sha256(PLAYERS.read_bytes()).hexdigest())
        self.assertEqual(result["provenance"]["input_sha256"]["report"],
                         hashlib.sha256(REPORT.read_bytes()).hexdigest())
        self.assertEqual(result["provenance"]["input_sha256"]["samples"],
                         hashlib.sha256(SAMPLES.read_bytes()).hexdigest())
        self.assertEqual(result["provenance"]["workflow_revision"],
                         subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())
        self.assertFalse(next(p for p in result["player_summaries"] if p["id"] == "fffa744b")["model_covered"])
        self.assertEqual(result["provenance"]["optimizer_status"], "OWNERSHIP_INCOMPLETE_DIAGNOSTIC_ONLY")
        repeat = Path("/tmp/opencode/production-workflow-cli-test-output-repeat.json")
        repeat.unlink(missing_ok=True)
        second = subprocess.run(self.command(repeat), cwd=ROOT, env={"PYTHONPATH": str(ROOT)},
                                capture_output=True, text=True, timeout=180)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(repeat.read_bytes(), raw)
        third = subprocess.run(self.command(output), cwd=ROOT, env={"PYTHONPATH": str(ROOT)},
                               capture_output=True, text=True, timeout=180)
        self.assertNotEqual(third.returncode, 0)
        self.assertIn("Refuse to overwrite", third.stderr)

    def test_source_side_mismatch_is_rejected(self):
        changed = json.loads(PLAYERS.read_text())
        changed["players"][0]["side"] = "SL"
        path = Path("/tmp/opencode/production-workflow-cli-mismatch-players.json")
        path.write_text(json.dumps(changed))
        output = Path("/tmp/opencode/production-workflow-cli-mismatch-output.json")
        output.unlink(missing_ok=True)
        result = subprocess.run(self.command(output, players=path), cwd=ROOT,
                                env={"PYTHONPATH": str(ROOT)}, capture_output=True, text=True, timeout=180)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("source side contradicts", result.stderr)
        self.assertFalse(output.exists())

    def test_invalid_report_is_not_normalized_into_research(self):
        changed = json.loads(REPORT.read_text())
        changed["status"] = "UNVERIFIED"
        changed["research_only"] = False
        path = Path("/tmp/opencode/production-workflow-cli-invalid-report.json")
        path.write_text(json.dumps(changed))
        output = Path("/tmp/opencode/production-workflow-cli-invalid-output.json")
        output.unlink(missing_ok=True)
        result = subprocess.run(self.command(output, report=path), cwd=ROOT,
                                env={"PYTHONPATH": str(ROOT)}, capture_output=True, text=True, timeout=180)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Verified pre-toss scenario report", result.stderr)
        self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
