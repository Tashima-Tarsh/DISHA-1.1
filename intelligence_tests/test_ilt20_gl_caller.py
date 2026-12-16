from collections import Counter
import hashlib
import json
from types import SimpleNamespace

import numpy as np
import pytest

from gl_engine.intelligence.ilt20_fielding import build_models, fit_ilt20_fielding
from gl_engine.intelligence.ilt20_gl import (
    archive_binding, contest_reconciliation, evaluate_prospective_forecast,
    prediction_document, validate_contest_result, validate_fixture,
)
from scripts.run_ilt20_gl_caller import execute


def document(match_id="ilt20-1", day="2025-01-01", created="2025-01-01"):
    return {"meta": {"created": created},
            "info": {"match_type": "T20", "gender": "male", "overs": 20, "balls_per_over": 6,
                     "dates": [day], "event": {"name": "International League T20"},
                     "registry": {"people": {"A": "aaaaaaaa", "B": "bbbbbbbb", "F": "ffffffff", "N": "eeeeeeee"}}},
            "innings": [{"overs": [{"over": 0, "deliveries": [
                {"batter": "A", "non_striker": "N", "bowler": "B", "runs": {"batter": 0, "extras": 0, "total": 0},
                 "wickets": [{"kind": "caught", "player_out": "A", "fielders": [{"name": "F"}]}]}
            ]}]}]}


def test_ilt20_fielding_uses_only_pre_cutoff_evidence(tmp_path):
    (tmp_path / "ilt20-1.json").write_text(json.dumps(document()))
    (tmp_path / "ilt20-2.json").write_text(json.dumps(document("ilt20-2", "2026-01-01", "2026-01-01")))
    evidence = fit_ilt20_fielding(tmp_path, before="2026-01-01")
    assert evidence["matches"] == 1
    assert evidence["fielders"] == Counter({"ffffffff": 1})
    _, chooser, metadata = build_models(evidence, rng=np.random.default_rng(42))
    assert chooser(SimpleNamespace(dismissal="caught", fielding_team=("ffffffff", "bbbbbbbb"), wicketkeeper=None)) == "ffffffff"
    assert metadata["run_out_directness"] == "UNREPORTED_OR_INDIRECT_ONLY_NOT_INFERRED"


def test_fixture_and_prospective_contest_inputs_fail_closed():
    with pytest.raises(ValueError, match="International League"):
        validate_fixture({"competition": "Big Bash League"})
    forecast = {"match_id": "ilt20-1", "created_at": "2026-12-16T08:00:00+00:00"}
    with pytest.raises(ValueError, match="entries"):
        validate_contest_result({"match_id": "ilt20-1", "source": "caller", "observed_at": "2026-12-16T10:00:00+00:00"}, forecast)
    with pytest.raises(ValueError, match="start"):
        prediction_document({"match_id": "ilt20-1", "start_utc": "2026-12-16T08:00:00+00:00"}, created_at="2026-12-16T08:00:00+00:00")


def test_invalid_caller_fixture_stops_before_loading_model(tmp_path):
    fixture = tmp_path / "fixture.json"
    fixture.write_text(json.dumps({"competition": "Big Bash League"}))
    with pytest.raises(ValueError, match="International League"):
        execute(SimpleNamespace(fixture=str(fixture)))


def test_archive_binding_uses_two_historical_digest_protocols(tmp_path):
    raw = json.dumps(document()).encode()
    (tmp_path / "ilt20-1.json").write_bytes(raw)
    model_hash = hashlib.sha256(b"ilt20-1\0" + hashlib.sha256(raw).digest()).hexdigest()
    evidence_hash = hashlib.sha256(json.dumps({"ilt20-1": hashlib.sha256(raw).hexdigest()}, sort_keys=True).encode()).hexdigest()
    result = archive_binding(tmp_path, {"archive_sha256": model_hash, "as_of": "2025-01-01"},
                             {"archive_sha256": evidence_hash, "matches": 1, "as_of": "2025-01-01"})
    assert result["archive_scope_match"] is True
    assert result["binding"] == "SAME_MATCH_SET_DISTINCT_DIGEST_PROTOCOLS"


def test_actual_contest_result_is_one_observation_not_calibration():
    forecast = {"forecast_id": "f", "match_id": "ilt20-1", "created_at": "2026-12-11T10:00:00+00:00", "gl": {}}
    observed = {"match_id": "ilt20-1", "source": "caller-observed-contest", "observed_at": "2026-12-11T20:00:00+00:00",
                "my_entry_id": "mine", "entries": [{"entry_id": "mine", "rank": 2, "score": 700},
                                                       {"entry_id": "other", "rank": 1, "score": 750}]}
    result = contest_reconciliation(forecast, observed)
    assert result["actual_rank"] == 2 and result["actual_percentile"] == 50
    assert result["rank_calibration_status"] == "ONE_OBSERVATION_NOT_CALIBRATION"


def test_player_reconciliation_requires_complete_actual_points():
    forecast = {"forecast_id": "f", "match_id": "ilt20-1", "created_at": "2026-12-11T10:00:00+00:00",
                "player_ids": ["a", "b"], "joint_samples": [[1, 2], [3, 4]],
                "fixture": {"scoring_rules": {"version": "test"}}}
    with pytest.raises(ValueError, match="alignment"):
        evaluate_prospective_forecast(forecast, actual_player_points={"a": 1}, actual_at="2026-12-11T20:00:00+00:00", result_source="caller")


def test_reconciliation_cli_end_to_end_synthetic_contract(tmp_path):
    from scripts.reconcile_ilt20_gl import run
    forecast = {"forecast_id": "f", "match_id": "ilt20-1", "created_at": "2026-12-11T10:00:00+00:00",
                "player_ids": ["a", "b"], "joint_samples": [[1, 2], [3, 4]], "gl": {},
                "fixture": {"scoring_rules": {"version": "test"}}}
    observed = {"schema_version": "disha.ilt20.gl.observed.v1", "match_id": "ilt20-1",
                "source": "synthetic-contract-test", "observed_at": "2026-12-11T20:00:00+00:00",
                "player_points": {"a": 2, "b": 4}, "my_entry_id": "mine",
                "entries": [{"entry_id": "mine", "rank": 2, "score": 700}, {"entry_id": "other", "rank": 1, "score": 750}]}
    f, o, output = tmp_path / "forecast.json", tmp_path / "observed.json", tmp_path / "result.json"
    f.write_text(json.dumps(forecast)); o.write_text(json.dumps(observed))
    run(SimpleNamespace(forecast=str(f), observed=str(o), output=str(output), s3_bucket=None, s3_prefix=None))
    report = json.loads(output.read_text())
    assert report["player_validation"]["n_players"] == 2
    assert report["contest"]["actual_rank"] == 2
    assert report["promotion"] is False
