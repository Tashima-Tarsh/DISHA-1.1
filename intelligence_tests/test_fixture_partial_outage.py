"""Regression coverage for partial provider failures and cached detail freshness."""
from types import SimpleNamespace
from unittest.mock import patch

from gl_engine.providers.espn import ESPNCricinfoClient
from gl_engine.intelligence.fixture_feed import refresh, read_detail


class Store:
    def __init__(self, cached):
        self.objects = {"fixture-feed/v1/latest.json": cached}
        self.writes = []

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            from botocore.exceptions import ClientError
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": SimpleNamespace(read=lambda size=-1: self.objects[Key])}

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.objects[Key] = Body
        self.writes.append(Key)


def raw(provider_id=1561038):
    return {
        "objectId": provider_id,
        "slug": "alpha-vs-bravo-test",
        "stage": "RUNNING", "state": "LIVE", "format": "T20",
        "startTime": "2026-12-08T05:00:00.000Z",
        "teams": [
            {"team": {"id": 1, "longName": "Alpha"}, "score": "120/4", "scoreInfo": "15 ov"},
            {"team": {"id": 2, "longName": "Bravo"}, "score": "110/6", "scoreInfo": "15 ov"},
        ],
        "series": {"slug": "test-series", "objectId": 42, "longName": "International Test Series"},
        "ground": {"name": "Actual Ground", "town": {"name": "Actual City"}},
    }


def test_partial_provider_failure_retains_cached_fixture_and_marks_stale():
    previous = {
        "observed_at": "2026-12-21T00:00:00+00:00",
        "matches": [{"id": "cricbuzz:1", "provider": "cricbuzz", "provider_id": "1",
                     "teams": ["Alpha", "Bravo"], "status": "UPCOMING"}],
        "quarantine": [],
    }
    import json
    store = Store(json.dumps(previous).encode())

    class Good:
        def discover(self):
            return [ESPNCricinfoClient().normalize_match(raw())], {"status": "OK", "count": 1}

    class Outage:
        def discover(self):
            return [], {"status": "UNAVAILABLE", "error_type": "TimeoutError"}

    snapshot = refresh(store, "bucket", espn=Good(), cricbuzz=Outage(), detail_limit=0)
    assert snapshot["stale"] is False
    assert snapshot["partial_outage"] is True
    cached = next(m for m in snapshot["matches"] if m["id"] == "cricbuzz:1")
    assert cached["stale"] is True
    assert cached["verification"] == "CACHED_SOURCE_OBSERVATION_NOT_CURRENT"
    assert snapshot["partial_outage"] is True


def test_total_outage_retains_prior_catalog_instead_of_publishing_empty_current():
    import json
    previous = {
        "observed_at": "2026-12-22T12:00:00+00:00", "last_successful_observed_at": "2026-12-22T12:00:00+00:00",
        "matches": [{"id": "espn_public:1", "provider": "espn_public", "provider_id": "1",
                     "teams": ["Alpha", "Bravo"], "status": "UPCOMING", "start_utc": "2026-12-23T12:00:00+00:00"},
                    {"id": "cricbuzz_web:2", "provider": "cricbuzz_web", "provider_id": "2",
                     "teams": ["Alpha", "Bravo"], "status": "UPCOMING", "start_utc": "2026-12-23T12:00:00+00:00"}],
        "quarantine": [],
    }
    store = Store(json.dumps(previous).encode())

    class Outage:
        def discover(self):
            return [], {"status": "UNAVAILABLE", "error_type": "TimeoutError"}

    snapshot = refresh(store, "bucket", espn=Outage(), cricbuzz=Outage(), detail_limit=0)
    assert snapshot["stale"] is True
    assert snapshot["partial_outage"] is False
    assert len(snapshot["matches"]) == 2
    assert all(match["stale"] is True for match in snapshot["matches"])
    assert snapshot["last_successful_observed_at"] == previous["last_successful_observed_at"]


def test_repeated_outages_preserve_quarantine_without_duplicate_growth():
    import json
    conflict = {"reason": "CONFLICTING_SOURCE_OBSERVATIONS", "matches": [{"id": "one"}]}
    previous = {"observed_at": "2026-12-21T00:00:00+00:00", "matches": [], "quarantine": [conflict]}
    store = Store(json.dumps(previous).encode())
    for _ in range(2):
        snapshot = refresh(store, "bucket", espn=type("Good", (), {"discover": lambda self: ([ESPNCricinfoClient().normalize_match(raw())], {"status": "OK", "count": 1})})(), cricbuzz=type("Outage", (), {"discover": lambda self: ([], {"status": "UNAVAILABLE"})})(), detail_limit=0)
        store.objects["fixture-feed/v1/latest.json"] = json.dumps(snapshot).encode()
    assert snapshot["quarantine"] == [conflict]


def test_detail_failure_never_returns_stale_cached_detail_as_current():
    detail_key = "fixture-feed/v1/details/espncricinfo-1561038.json"
    store = Store(b'{"matches": [], "sources": {}, "observed_at": null, "quarantine": []}')
    store.objects[detail_key] = b'{"playing_xi": {"A": []}, "toss": {"winner": "Alpha", "decision": "bat"}, "observed_at": "2026-12-01T00:00:00+00:00"}'

    class Good:
        def discover(self):
            return [ESPNCricinfoClient().normalize_match(raw())], {"status": "OK", "count": 1}

        def detail(self, match, include_commentary=True):
            raise TimeoutError("timed out")

    class Empty:
        def discover(self):
            return [], {"status": "UNAVAILABLE", "error_type": "TimeoutError"}

    snapshot = refresh(store, "bucket", espn=Good(), cricbuzz=Empty(), detail_limit=1)
    assert snapshot["matches"][0]["detail_status"] == "DETAIL_UNAVAILABLE"
    cached = read_detail(store, "bucket", "espncricinfo", "1561038")
    assert cached["status"] == "STALE_DETAIL_NOT_CURRENT"


def test_persisted_detail_and_health_have_consistent_freshness():
    previous = b'{"matches": [], "sources": {}, "observed_at": null, "quarantine": []}'
    store = Store(previous)

    class Good:
        def discover(self):
            return [ESPNCricinfoClient().normalize_match(raw())], {"status": "OK", "count": 1}

        def detail(self, match, include_commentary=True):
            return {"observed_at": "2026-12-22T12:00:00+00:00", "evidence": {"scorecard": {"content": {}}}, "errors": {}}

    class Empty:
        def discover(self):
            return [], {"status": "UNAVAILABLE", "error_type": "TimeoutError"}

    snapshot = refresh(store, "bucket", espn=Good(), cricbuzz=Empty(), detail_limit=1)
    assert snapshot["matches"][0]["detail_status"] == "SOURCE_RETRIEVED"
    assert snapshot["matches"][0]["status"] == "LIVE"
    assert snapshot["details_retrieved"] == 1
    detail = read_detail(store, "bucket", "espncricinfo", "1561038")
    assert detail["status"] == "SOURCE_RETRIEVED"


def test_fresh_rows_from_partial_provider_are_current_and_cached_rows_not_polled():
    import json
    prior = {"id":"espncricinfo:old","provider":"espncricinfo","provider_id":"old",
             "match_slug":"old","teams":["Other","Team"],"status":"LIVE"}
    store=Store(json.dumps({"matches":[prior],"quarantine":[]}).encode())
    class Partial:
        def discover(self):
            return [ESPNCricinfoClient().normalize_match(raw())], {"status":"OK","series_errors":{"42":"404"}}
        def detail(self,match,include_commentary=False):
            assert match["provider_id"] != "old"
            return {"observed_at":"2026-12-23T00:00:00Z","evidence":{}}
    class Empty:
        def discover(self):
            return [], {"status":"OK"}
    snapshot=refresh(store,"bucket",espn=Partial(),cricbuzz=Empty(),detail_limit=8)
    assert snapshot["partial_outage"]
    current=next(m for m in snapshot["matches"] if m["provider_id"]!="old")
    assert current["stale"] is False and current["source_coverage_partial"] is True
    assert current["detail_status"]=="SOURCE_RETRIEVED"
    assert next(m for m in snapshot["matches"] if m["provider_id"]=="old")["stale"] is True
