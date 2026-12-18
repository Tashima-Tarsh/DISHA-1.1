from datetime import date
from types import SimpleNamespace

import numpy as np

from gl_engine.intelligence.full_match_research import evaluate_fixture


def test_evaluate_fixture_forwards_aligned_opportunities(monkeypatch):
    registry = {f"p{i}": f"{i:08x}" for i in range(22)}
    teams = ["A", "B"]
    info = {"teams": teams, "players": {t: [f"p{i}" for i in range(start, start + 11)] for t, start in [("A", 0), ("B", 11)]},
            "dates": ["2024-01-02"], "match_type": "T20", "gender": "male",
            "registry": {"people": registry}, "toss": {"winner": "A", "decision": "bat"},
            "venue": "test", "outcome": {}}
    document = {"info": info, "match_id": "test"}
    index = {f"batter={pid}": 0 for pid in registry.values()}
    index.update({f"bowler={pid}": 0 for pid in registry.values()})
    model = SimpleNamespace(match_format="T20", artifact={"gender": "male", "as_of": "2024-01-01"}, index=index)
    evidence = SimpleNamespace(data={"gender": "male", "players": {}}, match_format="T20",
                               require_prior=lambda d: None,
                               opportunities=lambda ids, opposing, **kwargs: (np.arange(121).reshape(11, 11).tolist(), list(range(11))))
    calls = {}
    result = {"team_totals": {"A": [100, 110], "B": [90, 95]}, "wickets": {"A": [5, 6], "B": [4, 5]},
              "players": {}, "covariance": np.zeros((22, 22)), "winners": ["A", "A"]}
    def research(*args, **kwargs):
        calls.update(kwargs)
        return result
    monkeypatch.setattr("gl_engine.intelligence.full_match_research.research_match", research)
    monkeypatch.setattr("gl_engine.intelligence.full_match_research.observed_result", lambda d, m: {"match_id": m, "team_totals": {"A": 100, "B": 90}, "winner": "A"})
    from gl_engine.intelligence.population_prior import PopulationColdStart
    wrapped = PopulationColdStart(model, gender="male", resolved_ids=set(registry.values()))
    assert wrapped.match_format == model.match_format and wrapped.artifact is model.artifact and wrapped.index is model.index
    evaluate_fixture(document, model=wrapped, identity_evidence=evidence, n_sims=2)
    for side in ("A", "B"):
        assert len(calls["opportunities"][side]["batting_logits"]) == 11
        assert len(calls["opportunities"][side]["bowling_weights"]) >= 5
