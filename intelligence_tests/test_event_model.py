import json
from collections import Counter

import pytest

from gl_engine.intelligence.event_model import DISMISSALS, EventPrior, ShrunkDismissalModel, extract_event


def registry():
    return {name: f"id-{name}" for name in ("a", "b", "c", "keeper")}


def test_compound_byes_and_run_out_preserve_fielder_identity():
    row = {"runs": {"batter": 0, "extras": 2, "total": 2}, "extras": {"byes": 2},
           "wickets": [{"kind": "run out", "player_out": "a", "fielders": [{"name": "c"}]}]}
    event = extract_event(row, registry())
    assert event["supported"] and event["legal"]
    assert event["extras"] == 2 and event["batter_runs"] == 0
    assert event["dismissals"][0]["fielders"][0]["id"] == "id-c"


def test_penalty_runs_are_preserved_as_team_extras():
    row = {"runs": {"batter": 0, "extras": 5, "total": 5}, "extras": {"penalty": 5}}
    event = extract_event(row, registry())
    assert event["supported"] and event["extra_types"]["penalty"] == 5


def test_no_ball_free_hit_and_legality():
    row = {"runs": {"batter": 4, "extras": 1, "total": 5}, "extras": {"noballs": 1}}
    event = extract_event(row, registry())
    assert event["free_hit_next"] and not event["legal"]


def test_unmapped_fielder_is_explicitly_unsupported():
    row = {"runs": {"batter": 0, "extras": 0, "total": 0},
           "wickets": [{"kind": "caught", "player_out": "a", "fielders": [{"name": "unknown"}]}]}
    event = extract_event(row, registry())
    assert not event["supported"] and event["reason"] == "unmapped_fielder_identity"


def test_unsupported_dismissal_is_not_silently_mapped():
    row = {"runs": {"batter": 0, "extras": 0, "total": 0},
           "wickets": [{"kind": "retired out", "player_out": "a"}]}
    assert not extract_event(row, registry())["supported"]


def test_global_prior_uses_declared_smoothing_strength():
    model = EventPrior(Counter({"caught": 100}), strength=100)
    probabilities = model.probabilities()
    assert probabilities["caught"] == pytest.approx(4 / 7)
    assert sum(probabilities.values()) == pytest.approx(1)
    stronger = EventPrior(Counter({"caught": 100}), strength=700).probabilities()
    assert stronger["caught"] < probabilities["caught"]


def test_empirical_prior_is_normalized_and_has_uncertainty():
    prior = EventPrior.fit("data/cricsheet/matches", before="2024-01-01", strength=40)
    if not prior.observations:
        pytest.skip("No supported historical dismissal in local smoke archive")
    probabilities = prior.probabilities()
    assert set(probabilities) == set(DISMISSALS)
    assert sum(probabilities.values()) == pytest.approx(1)
    assert all(0 < value < 1 for value in probabilities.values())


def test_shrunk_dismissal_model_uses_phase_venue_and_global_fallback():
    model = ShrunkDismissalModel(Counter({"caught": 90, "bowled": 10}),
                                 {("POWERPLAY", "V"): Counter({"bowled": 10})}, strength=40)
    assert sum(model.conditional_probabilities("POWERPLAY", "V").values()) == pytest.approx(1)
    assert model.conditional_probabilities("POWERPLAY", "V")["bowled"] > model.global_probabilities["bowled"]
    assert sum(model.conditional_probabilities("DEATH", "Unknown").values()) == pytest.approx(1)
    assert model.conditional_probabilities("DEATH", "Unknown")["caught"] > model.conditional_probabilities("DEATH", "Unknown")["bowled"]
