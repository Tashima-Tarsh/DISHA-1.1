import numpy as np
import pytest

from gl_engine.intelligence.bbl_simulation import BblEvidenceModel, build_evidence


def match(mid, day):
    return {"match_id": mid, "date": day, "sha256": mid * 64, "gender": "male"}


def row(mid, batter, runs, over=0):
    return {"match_id": mid, "batter_id": batter, "bowler_id": "bowler", "batter": "B",
            "runs": {"batter": runs, "extras": 0, "total": runs}, "over": over,
            "powerplay": "POWERPLAY", "venue": "Test Oval", "super_over": False, "wickets": []}


def test_history_is_bound_and_future_evidence_cannot_change_prediction():
    evidence = build_evidence([match("a", "2020-01-01"), match("b", "2024-01-01")],
                              [row("a", "known", 6), row("b", "known", 0)], before=__import__("datetime").date(2022, 1, 1))
    assert evidence["matches"] == 1
    assert evidence["players"]["known"]["batting"]["POWERPLAY"][5] == 1
    model = BblEvidenceModel(evidence, np.ones(9) / 9, strength=1)
    known = model(batter_id="known", bowler_id="bowler", phase="POWERPLAY")
    assert model.last_evidence["history_used"] is True
    assert known[5] > 0.5
    cold = model(batter_id="unknown", bowler_id="bowler", phase="POWERPLAY")
    assert model.last_evidence["fallback"] is True
    assert np.allclose(cold, np.ones(9) / 9)


def test_no_population_substitution_for_observed_history():
    evidence = {"players": {"known": {"matches": 4, "batting": {"POWERPLAY": [0, 0, 0, 0, 0, 10, 0, 0, 0]}}}}
    model = BblEvidenceModel(evidence, np.ones(9) / 9, strength=1)
    model.require_histories(["known"])
    with pytest.raises(ValueError, match="Missing BBL player history"):
        model.require_histories(["unknown"])
    p = model(batter_id="known", bowler_id="bowler", phase="POWERPLAY")
    assert p[5] > 0.9


def test_unsupported_retirement_is_not_fabricated_as_wicket():
    row_data = row("a", "known", 0)
    row_data["wickets"] = [{"kind": "retired hurt", "player_out": "B"}]
    evidence = build_evidence([match("a", "2020-01-01")], [row_data], before=__import__("datetime").date(2022, 1, 1))
    assert "known" not in evidence["players"]


def test_compound_dismissal_and_nonboundary_events_are_not_misclassified():
    from gl_engine.intelligence.bbl_simulation import _outcome
    assert _outcome({"runs": {"batter": 4, "extras": 0, "total": 4, "non_boundary": True}, "extras": {}}) is None
    assert _outcome({"runs": {"batter": 0, "extras": 0, "total": 0}, "extras": {}, "wickets": [{"kind": "bowled", "player_out": "B"}]}) is None
    assert _outcome({"runs": {"batter": 0, "extras": 1, "total": 1}, "extras": {"noballs": 1}, "wickets": [{"kind": "run out", "player_out": "B"}]}) == "NO_BALL"


def test_free_hit_never_has_bowler_credited_wicket():
    model = BblEvidenceModel({"players": {}}, np.ones(9) / 9)
    p = model(batter_id="cold", bowler_id="bowler", phase="POWERPLAY", free_hit=True)
    assert p[6] == 0
    assert np.isclose(p.sum(), 1)
