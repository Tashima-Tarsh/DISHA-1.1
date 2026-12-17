import inspect

from gl_engine.intelligence.full_match_research import evaluate_fixture


def test_full_match_propagates_model_format_to_simulator():
    source = inspect.getsource(evaluate_fixture)
    assert "match_format=model.match_format" in source
    assert '"wickets": {side: {"mean": float(np.mean(result["wickets"][side]))' in source
