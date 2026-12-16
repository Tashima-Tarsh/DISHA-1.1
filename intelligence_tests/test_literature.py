import pytest

from gl_engine.providers.literature import search_openalex


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"meta": {"count": 1}, "results": [{
            "id": "https://openalex.org/W1", "doi": "https://doi.org/example",
            "title": "Cricket forecasting", "publication_date": "2024-01-01",
            "cited_by_count": 0, "is_retracted": False,
            "authorships": [{"author": {"display_name": "Researcher"}}],
            "open_access": {"oa_url": "https://example.org/article"},
            "primary_location": {"landing_page_url": "https://doi.org/example"}}]}


class Session:
    def get(self, url, **kwargs):
        assert kwargs["params"]["per-page"] == 5
        return Response()


def test_literature_citations_are_bounded_and_not_model_validation():
    result = search_openalex("cricket forecasting", session=Session())
    assert result["count"] == 1 and result["total_available"] == 1
    assert result["records"][0]["authors"] == ["Researcher"]
    assert result["does_not_validate_or_promote_models"] is True


def test_literature_query_validation():
    for kwargs in ({"query": "x"}, {"query": "cricket", "limit": 0}, {"query": "cricket", "limit": 100}):
        with pytest.raises(ValueError):
            search_openalex(**kwargs)
