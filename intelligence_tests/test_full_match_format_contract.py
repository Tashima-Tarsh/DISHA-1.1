import inspect

from gl_engine.intelligence.full_match_research import evaluate_fixture


def test_full_match_propagates_model_format_to_simulator():
    source = inspect.getsource(evaluate_fixture)
    assert "match_format=model.match_format" in source
    assert '"wickets": {side: {"mean": float(np.mean(result["wickets"][side]))' in source


def test_full_match_passes_aligned_opportunities_to_simulator():
    source = inspect.getsource(evaluate_fixture)
    assert '"A": opportunity_matrix(a, b, identity_evidence, aw, aa)' in source
    assert '"B": opportunity_matrix(b, a, identity_evidence, bw, ab)' in source
    assert "opportunities=opportunities" in source


def test_full_match_uses_explicit_fit_cutoff_not_artifact_publication_date():
    source = inspect.getsource(evaluate_fixture)
    assert 'model.artifact.get("full_match_fit_cutoff", model.artifact.get("as_of"))' in source
    assert "Fixture date must follow model historical fit cutoff" in source
