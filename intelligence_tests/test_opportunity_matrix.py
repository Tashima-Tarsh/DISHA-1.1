import numpy as np

from gl_engine.intelligence.full_match_research import attack_for_side, opportunity_matrix


def test_opportunity_matrix_aligns_batting_and_bowling_evidence():
    class Evidence:
        def opportunities(self, ids, opposing, **kwargs):
            assert kwargs["all_observed_innings"] is True
            return np.zeros((11, 11)), np.ones(11)

    result = opportunity_matrix([{"id": f"p{i}"} for i in range(11)], [], Evidence(), {"a": 1., "b": 2.}, [{"id": "a"}, {"id": "b"}])
    assert len(result["batting_logits"]) == 11
    assert result["bowling_weights"] == [1., 2.]
    assert all(isinstance(value, float) for value in result["bowling_weights"])


def test_all_observed_workload_allows_absent_cold_start_but_rejects_incomplete_history():
    from gl_engine.intelligence.evidence import HistoricalEvidence
    complete = {"positions": [0] * 11, "bowl_innings": 2, "legal_balls": 12,
                "all_bowl_innings": 4, "all_legal_balls": 36}
    data = {"version": "strike-historical-evidence-v1", "gender": "male", "match_format": "T20",
            "as_of": "2023-01-01", "aliases": {}, "players": {"known": complete}}
    evidence = HistoricalEvidence(data)
    ids = ["known"] + [f"new{i}" for i in range(10)]
    _, weights = evidence.opportunities(ids, ids, all_observed_innings=True)
    assert weights[0] == 9 and not weights[1:].any()
    data["players"]["known"] = {"positions": [0] * 11, "bowl_innings": 2, "legal_balls": 12}
    try:
        evidence.opportunities(ids, ids, all_observed_innings=True)
    except ValueError as exc:
        assert "Rebuild evidence" in str(exc)
    else:
        raise AssertionError("Incomplete historical workload must fail closed")
