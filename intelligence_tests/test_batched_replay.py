import hashlib
import json
from pathlib import Path

import numpy as np
import pytest

from gl_engine.intelligence import batched_replay


def fixture(tmp_path, monkeypatch):
    monkeypatch.setattr(batched_replay, "_inputs", lambda *_: (
        {"seed": 42, "xi_evidence": "CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED",
         "population_fallback": {"status": "EMPIRICAL_POPULATION_FALLBACK_RESEARCH_ONLY"},
         "gender": "male", "match_id": "historical", "model": {"archive_sha256": "a" * 64}},
        [[{"id": f"p{i}"} for i in range(11)], [{"id": f"p{i}"} for i in range(11, 22)]],
        [[], []], {}))
    for name in ("fixture.json", "model.json"):
        (tmp_path / name).write_text("{}")
    return tmp_path / "fixture.json", tmp_path / "model.json"


@pytest.fixture(autouse=True)
def model_loading(monkeypatch):
    class Model:
        match_format = "T20"
        artifact = {"archive_sha256": "a" * 64}
    monkeypatch.setattr(batched_replay, "load_model", lambda *_: Model())


def fake_simulation(count, players, legal):
    scores = np.arange(count * 22, dtype=float).reshape(count, 22)
    return {"samples": scores, "player_ids": players, "coverage": "PARTIAL_SCORECARD_NO_FIELDING_OR_DISMISSAL_TYPES",
            "traces": [[{"legal_balls": legal // 2}, {"legal_balls": legal // 2}] for _ in range(count)]}


def test_batch_resume_reuses_scores_and_never_overwrites(tmp_path, monkeypatch):
    source, model = fixture(tmp_path, monkeypatch)
    root = tmp_path / "run"
    monkeypatch.setattr(batched_replay.PopulationColdStart, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "require_coverage", lambda *args: None)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "metadata", lambda *args: {"research_only": True})
    monkeypatch.setattr(batched_replay.BallByBallGenerativeSimulator, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(batched_replay.BallByBallGenerativeSimulator, "simulate_match_samples",
                        lambda self, *args, n_sims, **kwargs: fake_simulation(n_sims, [f"p{i}" for i in range(22)], 240))
    report = batched_replay.execute(source, model, root, total=6, batch_size=2, code_revision="test-revision")
    assert report["status"] == "RESEARCH_COMPLETE_NOT_CERTIFIED"
    assert report["confirmed_participants"] is False
    assert report["completed_trajectories"] == 6 and report["legal_deliveries"] == 1440
    assert len({b["seed"] for b in report["batches"]}) == 3
    assert np.load(root / "joint-scores-0001.npy").shape == (2, 22)
    assert [x["completed_trajectories"] for x in report["convergence"]] == [6]
    np.testing.assert_allclose(report["convergence"][0]["mean_points"], np.arange(2 * 22).reshape(2, 22).mean(axis=0))
    with pytest.raises(FileExistsError):
        batched_replay.execute(source, model, root, total=6, batch_size=2, code_revision="test-revision")


def test_checkpoint_resume_and_mismatch_are_explicit(tmp_path, monkeypatch):
    source, model = fixture(tmp_path, monkeypatch)
    root = tmp_path / "run"
    monkeypatch.setattr(batched_replay.PopulationColdStart, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "require_coverage", lambda *args: None)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "metadata", lambda *args: {"research_only": True})
    monkeypatch.setattr(batched_replay.BallByBallGenerativeSimulator, "__init__", lambda *args, **kwargs: None)
    calls = []
    def interrupted(self, *args, n_sims, **kwargs):
        calls.append(n_sims)
        if len(calls) == 2:
            raise RuntimeError("interrupted")
        return fake_simulation(n_sims, [f"p{i}" for i in range(22)], 240)
    monkeypatch.setattr(batched_replay.BallByBallGenerativeSimulator, "simulate_match_samples", interrupted)
    with pytest.raises(RuntimeError, match="interrupted"):
        batched_replay.execute(source, model, root, total=4, batch_size=2, code_revision="test-revision")
    report = batched_replay.execute(source, model, root, total=4, batch_size=2, code_revision="test-revision")
    assert calls == [2, 2, 2]
    assert np.array_equal(np.load(root / "joint-scores-0000.npy"), fake_simulation(2, [], 240)["samples"])
    config = json.loads((root / "configuration.json").read_text())
    (root / "batch-0000.json").write_text(json.dumps({**json.loads((root / "batch-0000.json").read_text()), "count": 99}))
    resumed = root.parent / "resumed"
    resumed.mkdir()
    (resumed / "configuration.json").write_text(json.dumps(config))
    (resumed / "batch-0000.json").write_text((root / "batch-0000.json").read_text())
    with pytest.raises(ValueError, match="Checkpoint mismatch"):
        batched_replay.execute(source, model, resumed, total=4, batch_size=2, code_revision="test-revision")


def test_single_trajectory_and_model_provenance_are_bounded(tmp_path, monkeypatch):
    source, model = fixture(tmp_path, monkeypatch)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "require_coverage", lambda *args: None)
    monkeypatch.setattr(batched_replay.PopulationColdStart, "metadata", lambda *args: {"research_only": True})
    monkeypatch.setattr(batched_replay.BallByBallGenerativeSimulator, "__init__", lambda *args, **kwargs: None)
    monkeypatch.setattr(batched_replay.BallByBallGenerativeSimulator, "simulate_match_samples",
                        lambda self, *args, n_sims, **kwargs: fake_simulation(n_sims, [f"p{i}" for i in range(22)], 240))
    report = batched_replay.execute(source, model, tmp_path / "single", total=1, batch_size=1, code_revision="test-revision")
    assert report["convergence"][0]["mean_points_mcse"] is None
    class WrongModel:
        match_format = "T20"
        artifact = {"archive_sha256": "b" * 64}
    monkeypatch.setattr(batched_replay, "load_model", lambda *_: WrongModel())
    with pytest.raises(ValueError, match="Model provenance"):
        batched_replay.execute(source, model, tmp_path / "wrong-model", total=1, batch_size=1, code_revision="test-revision")
