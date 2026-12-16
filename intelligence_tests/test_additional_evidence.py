import pytest

from gl_engine.providers.additional_evidence import nasa_power_hourly, search_arxiv, rainviewer_metadata


class Response:
    content = b'''<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom">
      <entry><id>https://arxiv.org/abs/1</id><title>Cricket model</title>
      <published>2024-01-01T00:00:00Z</published><updated>2024-01-02T00:00:00Z</updated>
      <author><name>Researcher</name></author><summary>Study</summary></entry></feed>'''

    def raise_for_status(self):
        return None

    def json(self):
        return {"version": "2.0", "host": "https://example", "generated": 1,
                "radar": {"past": [{"time": 1}], "nowcast": []}, "satellite": {"infrared": []}}


class Session:
    def get(self, url, **kwargs):
        return Response()


def test_arxiv_citations_and_rainviewer_metadata_have_limits():
    result = search_arxiv("cricket", session=Session())
    assert result["count"] == 1 and result["records"][0]["authors"] == ["Researcher"]
    assert result["does_not_validate_or_promote_models"] is True
    assert rainviewer_metadata(session=Session())["radar_past_count"] == 1
    with pytest.raises(ValueError):
        search_arxiv("cricket", limit=0)
    with pytest.raises(ValueError):
        search_arxiv("cricket", before="2024-01-01")


def test_nasa_response_requires_complete_parameter_schema():
    with pytest.raises(ValueError, match="Incomplete"):
        nasa_power_hourly(latitude=1, longitude=1, start_date="2024-01-01", end_date="2024-01-02", session=Session())
