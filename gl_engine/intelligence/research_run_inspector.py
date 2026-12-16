"""Independently inspect a published historical research run without promotion.

Local integrity/convergence verification is not AWS readiness or predictive
certification. Completed evidence is never modified by this command.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def inspect_run(root):
    root = Path(root)
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    if manifest.get("schema_version") != 1 or manifest.get("project") != "DISHA-1.1":
        raise ValueError("Unsupported research run")
    if manifest.get("status") != "RESEARCH_COMPLETE_NOT_CERTIFIED":
        raise ValueError("Run is not a completed historical research run")
    if manifest.get("predictive_certification") is not False or manifest.get("production_eligible") is not False:
        raise ValueError("Unexpected certification state")
    count = manifest["completed_trajectories"]
    if type(count) is not int or count <= 0 or sum(batch["count"] for batch in manifest["batches"]) != count:
        raise ValueError("Invalid trajectory count")
    if manifest["legal_deliveries"] != sum(batch["legal_deliveries"] for batch in manifest["batches"]):
        raise ValueError("Legal-delivery accounting mismatch")
    artifacts = manifest["artifacts"]
    for name, record in artifacts.items():
        path = root / record["filename"]
        if Path(record["filename"]).name != record["filename"] or not path.is_file():
            raise ValueError("Invalid artifact path: " + name)
        if path.stat().st_size != record["size"] or _digest(path) != record["sha256"]:
            raise ValueError("Artifact integrity mismatch: " + name)
    players = manifest["batches"][0]["player_ids"]
    if len(players) != 22 or len(set(players)) != 22:
        raise ValueError("Exactly 22 distinct canonical participants required")
    matrix_path = root / artifacts["joint_scores"]["filename"]
    samples = np.load(matrix_path, allow_pickle=False, mmap_mode="r")
    if samples.shape != (count, 22) or samples.dtype.kind != "f" or not np.isfinite(samples).all():
        raise ValueError("Invalid joint-score matrix")
    for batch in manifest["batches"]:
        if batch["player_ids"] != players:
            raise ValueError("Batch player identity mismatch")
    lineup = json.loads((root / artifacts["lineup_inputs"]["filename"]).read_bytes())
    if lineup.get("player_ids") != players:
        raise ValueError("Lineup identity mismatch")
    evaluation_path = root / artifacts["evaluation"]["filename"]
    evaluation = json.loads(evaluation_path.read_bytes())
    if evaluation.get("status") != "INDEPENDENT_MATRIX_VERIFIED_NOT_PREDICTIVE_CERTIFICATION":
        raise ValueError("Independent matrix evaluation required")
    if evaluation.get("checksum_verified") is not True:
        raise ValueError("Evaluation checksum scope mismatch")
    checkpoints = {}
    for checkpoint in manifest["convergence"]:
        n = checkpoint["completed_trajectories"]
        if type(n) is not int or not 0 < n <= count:
            raise ValueError("Invalid convergence checkpoint")
        observed = np.asarray(samples[:n], dtype=np.float64)
        mean = observed.mean(axis=0)
        mcse = observed.std(axis=0, ddof=1) / np.sqrt(n) if n > 1 else None
        recorded = next((item for item in evaluation.get("convergence", [])
                         if item.get("completed_trajectories") == n), None)
        if recorded is None or not np.allclose(mean, recorded["mean_points"], rtol=0, atol=1e-10):
            raise ValueError("Evaluation convergence mean mismatch")
        if not np.allclose(mean, checkpoint["mean_points"], rtol=0, atol=1e-10):
            raise ValueError("Manifest convergence mean mismatch")
        if mcse is not None and not np.allclose(mcse, checkpoint["mean_points_mcse"], rtol=0, atol=1e-10):
            raise ValueError("Convergence uncertainty mismatch")
        checkpoints[str(n)] = {"independently_recomputed": True}
    return {"status": "LOCAL_RESEARCH_INTEGRITY_VERIFIED_NOT_CERTIFIED",
            "match_id": manifest["match_id"], "run_id": manifest["run_id"],
            "manifest_sha256": _digest(manifest_path), "completed_trajectories": count,
            "matrix_shape": list(samples.shape), "matrix_finite": True,
            "artifact_count_verified": len(artifacts), "convergence": checkpoints,
            "confirmed_participants": manifest["confirmed_participants"],
            "designated_roles_verified": manifest["designated_roles_verified"],
            "predictive_certification": False, "production_eligible": False,
            "production_gate": "BLOCKED_CONFIRMED_FIXTURE_ROLES_AWS_AND_PREDICTIVE_EVIDENCE_REQUIRED"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory")
    parser.add_argument("--output")
    args = parser.parse_args()
    result = inspect_run(args.run_directory)
    encoded = json.dumps(result, indent=2, allow_nan=False) + "\n"
    if args.output:
        output = Path(args.output)
        if output.exists():
            raise FileExistsError("Evaluation evidence is immutable")
        output.write_text(encoded)
    print(encoded, end="")


if __name__ == "__main__":
    main()
