from types import SimpleNamespace

from gl_engine.providers.espn import ESPNCricinfoClient
from gl_engine.providers.cricbuzz import CricbuzzClient
from gl_engine.intelligence.fixture_feed import confirmed_xi, reconcile, refresh, read_detail
from gl_engine.intelligence.polling import CircuitBreaker, retry, metrics


def raw(provider_id=1561038, status="LIVE"):
    return {
        "objectId": provider_id,
        "slug": "alpha-vs-bravo-test",
        "stage": "RUNNING" if status == "LIVE" else "FINISHED",
        "state": status,
        "format": "T20",
        "startTime": "2026-12-08T05:00:00.000Z",
        "teams": [
            {"team": {"id": 1, "longName": "Alpha"}, "score": "120/4", "scoreInfo": "15 ov"},
            {"team": {"id": 2, "longName": "Bravo"}, "score": "110/6", "scoreInfo": "15 ov"},
        ],
        "series": {"slug": "test-series", "objectId": 42, "longName": "International Test Series"},
        "ground": {"name": "Actual Ground", "town": {"name": "Actual City"}},
        "tossWinnerTeamId": 2,
        "tossWinnerChoice": 1,
    }


def test_discovery_normalizes_source_fields_and_slugs():
    match = ESPNCricinfoClient().normalize_match(raw())
    assert match["teams"] == ["Alpha", "Bravo"]
    assert match["format"] == "T20"
    assert match["scope"] == "domestic"
    assert match["series_slug"] == "test-series-42"
    assert match["match_slug"] == "alpha-vs-bravo-test-1561038"
    assert match["toss"] == {"winner": "Bravo", "decision": "bat"}
    assert match["playing_xi"] is None


def test_identity_reconciliation_and_conflicting_observations_quarantined():
    one = ESPNCricinfoClient().normalize_match(raw())
    duplicate = dict(one)
    duplicate["provider_references"] = []
    canonical, quarantine = reconcile([one, duplicate])
    assert len(canonical) == 1 and not quarantine
    conflicting = dict(one)
    conflicting["status"] = "UPCOMING"
    _, quarantine = reconcile([one, conflicting])
    assert len(quarantine) == 1


def test_confirmed_xi_is_separate_from_squads_and_requires_eleven_each():
    player = lambda i: {"player": {"objectId": i, "longName": f"Player {i}"}}
    detail = {"evidence": {"scorecard": {"content": {"innings": [
        {"team": {"longName": "Alpha"}, "inningBatsmen": [player(i) for i in range(11)]},
        {"team": {"longName": "Bravo"}, "inningBatsmen": [player(i + 11) for i in range(11)]},
    ]}}}}
    xi = confirmed_xi(detail, ["Alpha", "Bravo"])
    assert len(xi["Alpha"]) == 11 and len(xi["Bravo"]) == 11
    assert xi["Alpha"][0]["id"] == 0
    detail["evidence"]["scorecard"]["content"]["innings"][0]["inningBatsmen"].pop()
    assert confirmed_xi(detail, ["Alpha", "Bravo"]) is None


class FakeS3:
    def __init__(self):
        self.objects = {}

    def get_object(self, Bucket, Key):
        if Key not in self.objects:
            from botocore.exceptions import ClientError
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "GetObject")
        return {"Body": SimpleNamespace(read=lambda size=-1: self.objects[Key])}

    def put_object(self, Bucket, Key, Body, **kwargs):
        self.objects[Key] = Body


def test_refresh_isolates_provider_outage_and_persists_measured_health():
    class ESPN:
        def discover(self):
            return [ESPNCricinfoClient().normalize_match(raw())], {"status": "OK", "count": 1}

        def detail(self, match, include_commentary=True):
            return {"observed_at": "now", "evidence": {"scorecard": {"content": {}}}, "errors": {}}

    class Cricbuzz:
        def discover(self):
            return [], {"status": "UNAVAILABLE", "error_type": "ConnectionError"}

    store = FakeS3()
    snapshot = refresh(store, "bucket", espn=ESPN(), cricbuzz=Cricbuzz(), detail_limit=1)
    assert snapshot["sources"]["espncricinfo"]["status"] == "OK"
    assert snapshot["sources"]["cricbuzz"]["status"] == "UNAVAILABLE"
    assert len(snapshot["matches"]) == 1
    assert snapshot["stale"] is False
    assert store.objects["fixture-feed/v1/latest.json"]
    assert read_detail(store, "bucket", "cricbuzz", "x")["status"] == "NOT_POLLED"


def test_retry_is_bounded_and_breaker_opens_after_failures():
    calls = []
    def failure():
        calls.append(1)
        raise ConnectionError("offline")
    try:
        retry(failure, attempts=3, base_delay=0)
    except ConnectionError:
        pass
    assert len(calls) == 3
    breaker = CircuitBreaker(threshold=2)
    breaker.failure("espn")
    assert breaker.allow("espn")
    breaker.failure("espn")
    assert not breaker.allow("espn")
    breaker.success("espn")
    assert breaker.allow("espn")


def test_dead_letter_metric_only_when_all_sources_unavailable():
    value = metrics({"matches": [], "sources": {"a": {"status": "UNAVAILABLE"}, "b": {"status": "UNAVAILABLE"}}})
    assert value["dead_letter_required"] is True
    value = metrics({"matches": [], "sources": {"a": {"status": "OK"}}})
    assert value["dead_letter_required"] is False



def test_poll_budget_bounds_discovery_and_reports_unavailable():
    import threading
    import time
    release = threading.Event()

    class Blocked:
        def discover(self):
            release.wait(2)
            return [], {"status": "OK", "count": 0}

    class Fast:
        def discover(self):
            return [], {"status": "OK", "count": 0}

    started = time.monotonic()
    try:
        snapshot = refresh(FakeS3(), "bucket", espn=Blocked(), cricbuzz=Fast(),
                           poll_deadline_seconds=.05)
        assert time.monotonic() - started < .75
        assert snapshot["sources"]["espncricinfo"]["error_type"] == "PollDeadlineExceeded"
        assert snapshot["sources"]["cricbuzz"]["status"] == "OK"
        assert snapshot["stale"]
    finally:
        release.set()


def test_poll_budget_bounds_detail_reads():
    import threading
    import time
    release = threading.Event()

    class ESPN:
        def discover(self):
            return [ESPNCricinfoClient().normalize_match(raw())], {"status": "OK", "count": 1}

        def detail(self, match, include_commentary=True):
            release.wait(2)
            return {}

    class Cricbuzz:
        def discover(self):
            return [], {"status": "OK", "count": 0}

    started = time.monotonic()
    try:
        snapshot = refresh(FakeS3(), "bucket", espn=ESPN(), cricbuzz=Cricbuzz(),
                           detail_limit=1, poll_deadline_seconds=.05)
        assert time.monotonic() - started < .75
        assert snapshot["matches"][0]["detail_errors"]["detail"]["type"] == "PollDeadlineExceeded"
        assert snapshot["details_retrieved"] == 0
    finally:
        release.set()
