import numpy as np

from gl_engine.intelligence.full_match_research import opportunity_matrix


def test_opportunity_matrix_aligns_batting_and_bowling_evidence():
    class Evidence:
        def opportunities(self, ids, opposing):
            return np.zeros((11, 11)), np.ones(11)

    result = opportunity_matrix([{"id": f"p{i}"} for i in range(11)], [], Evidence(), {"a": 1., "b": 2.}, [{"id": "a"}, {"id": "b"}])
    assert len(result["batting_logits"]) == 11
    assert result["bowling_weights"] == [1., 2.]
    assert all(isinstance(value, float) for value in result["bowling_weights"])
