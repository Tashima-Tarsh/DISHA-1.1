import pytest

from gl_engine.providers.crossref import search_crossref


class Response:
    def raise_for_status(self):
        return None

    def json(self):
        return {"message": {"items": [{"DOI": "10.1/example", "title": ["Cricket forecasting"],
                                        "author": [{"given": "A", "family": "Researcher"}],
                                        "published": {"date-parts": [[2024]]},
                                        "URL": "https://doi.org/10.1/example", "is-referenced-by-count": 1}]}}


class Session:
    def get(self, url, **kwargs):
        assert kwargs["params"]["rows"] == 5
        return Response()


def test_crossref_citations_preserve_authors_and_doi():
    result = search_crossref("cricket forecasting", session=Session())
    assert result["count"] == 1 and result["records"][0]["doi"] == "10.1/example"
    assert result["records"][0]["authors"][0]["family"] == "Researcher"
    assert result["does_not_validate_or_promote_models"] is True


def test_crossref_limits_fail_closed():
    for kwargs in ({"query": "x"}, {"query": "cricket", "limit": 0}, {"query": "cricket", "limit": 100}):
        with pytest.raises(ValueError):
            search_crossref(**kwargs)
