from collections import Counter
import json
from types import SimpleNamespace

import numpy as np
import pytest

from gl_engine.intelligence.ilt20_fielding import build_models, fit_ilt20_fielding
from gl_engine.intelligence.ilt20_gl import prediction_document, validate_contest_result, validate_fixture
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
