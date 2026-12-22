"""ESPN provider failures remain explicit without retrying permanent 404s."""
from unittest.mock import Mock

import pytest
import requests

from gl_engine.providers.espn_site import ESPNSiteClient


def response(status=200, payload=None):
    result=Mock()
    result.status_code=status
    result.content=b"{}"
    result.json.return_value=payload if payload is not None else {}
    if status>=400:
        result.raise_for_status.side_effect=requests.HTTPError(f"{status} error",response=result)
    else:
        result.raise_for_status.return_value=None
    return result


def test_permanent_404_is_not_retried_and_has_structured_reason(monkeypatch):
    monkeypatch.setattr("gl_engine.providers.espn_site.time.sleep",lambda _:None)
    client=Mock();client.get.return_value=response(404)
    espn=ESPNSiteClient(client=client,timeout=2)
    with pytest.raises(requests.HTTPError):
        espn.get("https://example.invalid")
    assert client.get.call_count==1


def test_retryable_503_is_bounded_and_succeeds(monkeypatch):
    sleeps=[];monkeypatch.setattr("gl_engine.providers.espn_site.time.sleep",sleeps.append)
    client=Mock();client.get.side_effect=[response(503),response(200,{"events":[]})]
    espn=ESPNSiteClient(client=client,timeout=2)
    assert espn.get("https://example.invalid")=={"events":[]}
    assert client.get.call_count==2 and sleeps==[0.1]


def test_discover_distinguishes_permanent_series_absence_from_transient_failure():
    class Client(ESPNSiteClient):
        def __init__(self,error):
            super().__init__(timeout=1);self.error=error
        def get(self,url,params=None):
            if "personalized" in url:return {"sports":[{"slug":"cricket","leagues":[{"id":"24286","name":"Test series","events":[]}]}]}
            raise self.error
    permanent=requests.HTTPError("404",response=response(404))
    matches,health=Client(permanent).discover()
    assert matches==[] and health["series_errors"]["24286"]["type"]=="SOURCE_SERIES_NOT_FOUND"
    assert health["series_errors"]["24286"]["http_status"]==404
    assert health["series_errors"]["24286"]["retryable"] is False
    transient=requests.HTTPError("503",response=response(503))
    _,health=Client(transient).discover()
    assert health["series_errors"]["24286"]["type"]=="RETRYABLE_SOURCE_FAILURE"
    assert health["series_errors"]["24286"]["retryable"] is True
