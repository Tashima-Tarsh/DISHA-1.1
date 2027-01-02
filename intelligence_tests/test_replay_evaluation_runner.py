import json
from types import SimpleNamespace

import numpy as np
import pytest

from scripts.run_bbl_replay_evaluation import metrics, run


def test_metrics_are_deterministic_and_label_pooled_rank():
    rows = [
        {"raw": 20.0, "shrinkage": 40.0, "actual": 120.0},
        {"raw": 50.0, "shrinkage": 50.0, "actual": 40.0},
        {"raw": 70.0, "shrinkage": 60.0, "actual": 10.0},
    ]
    result = metrics(rows, "raw")
    assert result["players"] == 3
    assert result["mae"] == pytest.approx(56.666666666666664)
    assert result["actual_ge_100_recall"] == 0.0
    assert "pooled_top5_actual_recall" in result
    assert "top5_actual_recall" not in result


def test_protocol_rejects_tampered_artifact(tmp_path):
    protocol_path = tmp_path / "protocol.json"
    protocol_path.write_text(json.dumps({
        "schema": "disha.bbl.retrospective-replay.protocol.v1",
        "prospective_prelock": False, "promotion": False,
        "sims": 50, "seed_policy": "fixture_date_yyyymmdd",
        "artifacts": {"model_sha256": "0" * 64},
    }))
    model = tmp_path / "model.json"
    model.write_text("{}")
    with pytest.raises(ValueError, match="Protocol artifact mismatch: model_sha256"):
        run(SimpleNamespace(protocol=str(protocol_path), model=str(model),
                            evidence=str(tmp_path / "missing"), shrinkage=str(tmp_path / "missing"),
                            archive=str(tmp_path / "missing"), output=str(tmp_path / "out"),
                            source_revision="test", resume=False))


def test_immutable_output_is_not_overwritten(tmp_path, monkeypatch):
    protocol_path = tmp_path / "protocol.json"
    protocol_path.write_text(json.dumps({
        "schema": "disha.bbl.retrospective-replay.protocol.v1",
        "prospective_prelock": False, "promotion": False,
        "sims": 50, "seed_policy": "fixture_date_yyyymmdd",
        "artifacts": {"model_sha256": "0" * 64, "evidence_sha256": "0" * 64,
                      "shrinkage_sha256": "0" * 64, "archive_sha256": "0" * 64},
        "fixtures": [],
    }))
    output = tmp_path / "result.json"
    output.write_text("original")
    with pytest.raises(FileExistsError):
        run(SimpleNamespace(protocol=str(protocol_path), model=str(tmp_path / "model"),
                            evidence=str(tmp_path / "evidence"), shrinkage=str(tmp_path / "shrinkage"),
                            archive=str(tmp_path / "archive"), output=str(output),
                            source_revision="test", resume=False))
    assert output.read_text() == "original"
