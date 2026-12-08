"""Operational polling contracts shared by the Lambda fixture worker."""
from __future__ import annotations

from datetime import datetime, timezone
import time


class CircuitBreaker:
    """Small per-provider breaker; open circuit avoids hammering an outage."""

    def __init__(self, threshold: int = 3, cooldown_seconds: int = 120):
        self.threshold = threshold
        self.cooldown_seconds = cooldown_seconds
        self.failures: dict[str, int] = {}
        self.opened_at: dict[str, float] = {}

    def allow(self, provider: str) -> bool:
        opened = self.opened_at.get(provider)
        return opened is None or time.monotonic() - opened >= self.cooldown_seconds

    def success(self, provider: str) -> None:
        self.failures.pop(provider, None)
        self.opened_at.pop(provider, None)

    def failure(self, provider: str) -> None:
        count = self.failures.get(provider, 0) + 1
        self.failures[provider] = count
        if count >= self.threshold:
            self.opened_at[provider] = time.monotonic()


def retry(operation, attempts: int = 3, base_delay: float = 0.25):
    """Bounded retries with exponential backoff and no infinite polling."""
    error = None
    for attempt in range(attempts):
        try:
            return operation()
        except Exception as exc:
            error = exc
            if attempt + 1 < attempts:
                time.sleep(base_delay * (2 ** attempt))
    raise error


def metrics(snapshot: dict, event: dict | None = None) -> dict:
    """Structured CloudWatch-compatible operational metric record."""
    return {
        "metric_namespace": "DISHA/FixtureIngestion",
        "observed_at": datetime.now(timezone.utc).isoformat(),
        "fixture_count": len(snapshot.get("matches", [])),
        "quarantined_count": len(snapshot.get("quarantine", [])),
        "detail_count": snapshot.get("details_retrieved", 0),
        "stale": snapshot.get("stale", True),
        "sources": {name: {"status": value.get("status"), "count": value.get("count")}
                    for name, value in snapshot.get("sources", {}).items()},
        "dead_letter_required": all(value.get("status") != "OK" for value in snapshot.get("sources", {}).values()),
        "event": event or {},
    }
