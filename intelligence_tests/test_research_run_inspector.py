import hashlib
import json

import numpy as np
import pytest

from gl_engine.intelligence.research_run_inspector import inspect_run


def fixture(tmp_path):
    tmp_path.mkdir(parents=True, exist_ok=True)
    players = [f"p{i}" for i in range(22)]
    scores = np.arange(6 * 22, dtype=float).reshape(6, 22)
    np.save(tmp_path / "joint.npy", scores, allow_pickle=False)
    batch = {"count": 6, "player_ids": players, "legal_deliveries": 1200}
    checkpoint = {"completed_trajectories": 6, "mean_points": scores.mean(axis=0).tolist(),
                  "mean_points_mcse": (scores.std(axis=0, ddof=1) / np.sqrt(6)).tolist()}
    manifest = {"schema_version": 1, "project": "DISHA-1.1", "match_id": "match", "run_id": "run",
                "status": "RESEARCH_COMPLETE_NOT_CERTIFIED", "completed_trajectories": 6,
                "legal_deliveries": 1200, "batches": [batch], "convergence": [checkpoint],
                "confirmed_participants": False, "designated_roles_verified": False,
                "predictive_certification": False, "production_eligible": False, "artifacts": {}}
    for name, filename in (("joint_scores", "joint.npy"), ("lineup_inputs", "lineup.json"),
                            ("evaluation", "evaluation.json")):
        document = ({"status": "INDEPENDENT_MATRIX_VERIFIED_NOT_PREDICTIVE_CERTIFICATION",
                     "checksum_verified": True, "convergence": [checkpoint]}
                    if name == "evaluation" else {"player_ids": players} if name == "lineup_inputs" else {})
        (tmp_path / filename).write_text(json.dumps(document))
        payload = (tmp_path / filename).read_bytes()
        manifest["artifacts"][name] = {"filename": filename, "sha256": hashlib.sha256(payload).hexdigest(),
                                        "size": len(payload)}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest))
    return tmp_path, manifest


def test_real_published_run_reproduces_matrix_and_keeps_production_blocked():
    report = inspect_run("gl_research/runs/sw_mie_previous_xi_research/ilt20-300k-20261213-v2")
    assert report["completed_trajectories"] == 300000
    assert report["matrix_shape"] == [300000, 22]
    assert report["artifact_count_verified"] == 9
    assert report["convergence"] == {"50000": {"independently_recomputed": True},
                                      "100000": {"independently_recomputed": True},
                                      "300000": {"independently_recomputed": True}}
    assert report["production_eligible"] is False


def test_corrupt_matrix_and_certification_claim_fail_closed(tmp_path):
    root, manifest = fixture(tmp_path)
    (root / "joint.npy").write_bytes(b"invalid")
    with pytest.raises(ValueError, match="integrity"):
        inspect_run(root)
    root, manifest = fixture(tmp_path / "second")
    manifest["production_eligible"] = True
    (root / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="certification"):
        inspect_run(root)
