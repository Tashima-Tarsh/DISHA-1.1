import json
from datetime import date

import numpy as np
import pytest

from gl_engine.intelligence.delivery import OUTCOMES, load_model
from gl_engine.intelligence.hierarchical_delivery import (
    STATUS, _fit, _predict, collect, fit_candidate, frozen_rows, serialize,
)
from gl_engine.intelligence.population_prior import PopulationColdStart


def document(match_id, day, outcomes, *, venue="Test", created=None):
    deliveries = []
    for outcome in outcomes:
        row = {"batter": "A", "bowler": "B", "runs": {"batter": 0, "extras": 0, "total": 0}}
        if outcome in ("WIDE", "NO_BALL"):
            row["extras"] = {"wides" if outcome == "WIDE" else "noballs": 1}
            row["runs"].update(extras=1, total=1)
        elif outcome == "WICKET":
            row["wickets"] = [{"kind": "bowled", "player_out": "A"}]
        else:
            row["runs"].update(batter=int(outcome), total=int(outcome))
        deliveries.append(row)
    result = {"info": {"match_type": "T20", "gender": "male", "overs": 20,
                       "balls_per_over": 6, "dates": [day], "venue": venue,
                       "registry": {"people": {"A": "a", "B": "b"}}},
              "innings": [{"overs": [{"over": over, "deliveries": deliveries}
                                      for over in (0, 6, 15)]}]}
    if created:
        result["meta"] = {"created": created}
    return result


def records(tmp_path, outcomes=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    outcomes = outcomes or OUTCOMES
    for index, day in enumerate(("2024-01-01", "2024-02-01", "2024-03-01", "2024-04-01")):
        (tmp_path / f"m{index}.json").write_text(json.dumps(document(f"m{index}", day, outcomes)))
    return list(collect(tmp_path, gender="male"))


def test_same_day_and_backfilled_evidence_cannot_cross_cutoff(tmp_path):
    root = tmp_path / "archive"
    root.mkdir()
    data = records(root)
    late = document("late", "2024-01-02", OUTCOMES, created="2024-02-01")
    (root / "late.json").write_text(json.dumps(late))
    rows, excluded = frozen_rows(list(collect(root, gender="male")),
                                 train_end=date(2024, 2, 1), calibration_end=date(2024, 3, 1))
    assert excluded == 1
    assert rows["train"][0]["match_id"] == "m0"
    assert all(row["match_id"] != "late" for row in rows["train"])
    assert data[0]["deliveries"][0][3] == "POWERPLAY"


def test_sparse_player_is_shrunk_to_phase_prior():
    rows = [{"batter": "known", "bowler": "known", "over": 0, "phase": "POWERPLAY",
             "free_hit": False, "label": 0, "match_id": "m"}] * 100
    rows += [{"batter": "thin", "bowler": "known", "over": 0, "phase": "POWERPLAY",
              "free_hit": False, "label": 4, "match_id": "m"}]
    rows += [{"batter": "known", "bowler": "known", "over": 6, "phase": "MIDDLE",
              "free_hit": False, "label": 0, "match_id": "m"},
             {"batter": "known", "bowler": "known", "over": 15, "phase": "DEATH",
              "free_hit": False, "label": 0, "match_id": "m"}]
    tables = _fit(rows, over_strength=48, player_strength=120)
    prior = tables["phases"]["POWERPLAY"]
    sparse = _predict(tables, [{"batter": "thin", "bowler": "thin", "phase": "POWERPLAY",
                                 "free_hit": False}])[0]
    unknown = _predict(tables, [{"batter": "unknown", "bowler": "unknown", "phase": "POWERPLAY",
                                  "free_hit": False}])[0]
    assert np.allclose(unknown, prior)
    assert 0 < sparse[4] < 1
    assert np.isclose(sparse.sum(), 1)


def test_fit_report_and_loader_fail_closed(tmp_path):
    data = records(tmp_path / "archive")
    # A single synthetic smoke fixture cannot supply statistical qualification.
    (tmp_path / "archive" / "m1.json").write_text(json.dumps(document("m1", "2024-02-01", OUTCOMES + OUTCOMES)))
    data = list(collect(tmp_path / "archive", gender="male"))
    tables, report = fit_candidate(data, train_end=date(2024, 2, 1), calibration_end=date(2024, 3, 1))
    artifact = serialize(tables, report, gender="male", records=data)
    (tmp_path / "model.json").write_text(json.dumps(artifact))
    model = load_model(tmp_path / "model.json")
    probabilities = model(batter_id="a", bowler_id="b", phase="POWERPLAY", free_hit=True)
    assert probabilities[OUTCOMES.index("WICKET")] == 0
    assert np.isclose(probabilities.sum(), 1)
    assert model.artifact["status"] == STATUS
    assert report["candidate"]["selection"] == "PREDECLARED_SINGLE_CANDIDATE_NO_TEST_TUNING"
    assert report["promotion"] is False
    assert set(report["by_phase"]) == {"POWERPLAY", "MIDDLE", "DEATH"}
    with pytest.raises(ValueError, match="identity"):
        model(batter_id="missing", bowler_id="b", phase="POWERPLAY")


def test_population_fallback_preserves_context():
    class Model:
        artifact = {"gender": "male"}
        index = {"batter=a": 0, "bowler=b": 1}
        contextual = True
        def _context(self, venue, innings):
            if not venue:
                raise ValueError("venue required")
            return venue, innings
    prior = {"counts": {"male": {phase: {outcome: 1 for outcome in OUTCOMES}
                                  for phase in ("POWERPLAY", "MIDDLE", "DEATH")}}}
    model = PopulationColdStart(Model(), gender="male", resolved_ids={"a", "b", "c"}, prior=prior)
    model.require_coverage(["c"], ["b"])
    with pytest.raises(ValueError, match="venue required"):
        model(batter_id="c", bowler_id="b", phase="POWERPLAY")
    result = model(batter_id="c", bowler_id="b", phase="POWERPLAY", venue="Test", innings=1)
    assert np.isclose(result.sum(), 1)
