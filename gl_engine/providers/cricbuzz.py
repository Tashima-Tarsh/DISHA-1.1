"""Cricbuzz adapter using pycricbuzz==2.4.

The upstream mobile hostname can be unavailable. Health checks and ingestion
retain the actual error; ESPN remains an independent permitted source.
"""
from __future__ import annotations

from datetime import datetime, timezone
import requests


class CricbuzzClient:
    provider = "cricbuzz"
    source = "https://www.cricbuzz.com/"
    package = "pycricbuzz==2.4"
    package_commit = "e2c836e89de5b9f83dca8c842fdcba1d6dd1b033"

    def __init__(self, client=None, timeout: int = 15):
        self._client = client
        self.timeout = timeout

    @property
    def client(self):
        if self._client is None:
            from pycricbuzz import Cricbuzz
            self._client = Cricbuzz()
        return self._client

    def health(self, status, count=None, error=None, latency_ms=None) -> dict:
        return {
            "provider": self.provider,
            "url": self.source,
            "package": self.package,
            "package_commit": self.package_commit,
            "status": status,
            "count": count,
            "error_type": type(error).__name__ if error else None,
            "error": str(error)[:500] if error else None,
            "latency_ms": latency_ms,
            "observed_at": datetime.now(timezone.utc).isoformat(),
        }

    def _get(self, path: str):
        """Inspect current public JSON responses without altering library behavior."""
        url = self.source.rstrip("/") + path
        response = requests.get(url, timeout=self.timeout,
                                headers={"Accept": "application/json", "User-Agent": "DISHA/1.1"})
        response.raise_for_status()
        if not response.content:
            return {"status": "EMPTY_RESPONSE", "data": None}
        return response.json()

    def matches(self):
        return self.client.matches()

    def matchinfo(self, match_id):
        return self.client.matchinfo(match_id)

    def livescore(self, match_id):
        return self.client.livescore(match_id)

    def scorecard(self, match_id):
        return self.client.scorecard(match_id)

    def commentary(self, match_id):
        return self.client.commentary(match_id)

    def discover(self):
        started = datetime.now(timezone.utc).timestamp()
        try:
            items = self.matches()
            if not isinstance(items, list):
                raise TypeError("Cricbuzz matches must return a list")
            normalized = [self.normalize_match(x) for x in items]
            normalized = [x for x in normalized if x]
            latency = round(1000 * (datetime.now(timezone.utc).timestamp() - started), 1)
            return normalized, self.health("OK", len(normalized), latency_ms=latency)
        except Exception as exc:
            latency = round(1000 * (datetime.now(timezone.utc).timestamp() - started), 1)
            return [], self.health("UNAVAILABLE", 0, exc, latency)

    def normalize_match(self, raw: dict) -> dict | None:
        if not isinstance(raw, dict) or not raw.get("id"):
            raise ValueError("Missing source identity")
        if isinstance(raw.get("teams"), list):
            names = raw["teams"]
            if len(names) != 2 or not all(isinstance(x,str) and x.strip() for x in names) or names[0].casefold() == names[1].casefold():
                raise ValueError("Two actual source teams required")
            return {
                "id": f"cricbuzz:{raw['id']}", "provider": self.provider, "provider_id": str(raw["id"]),
                "source": self.source, "source_url": None, "teams": names,
                "team_ids": [None, None], "start_utc": raw.get("start_utc"), "end_utc": raw.get("end_utc"),
                "status": raw.get("status") if raw.get("status") in {"UPCOMING","LIVE","COMPLETED","CANCELLED"} else "UNKNOWN",
                "stage": None, "state": None, "status_text": raw.get("status_text"),
                "format": raw.get("format") if raw.get("format") in {"T20","IT20","ODI","T10","TEST"} else None,
                "provider_format": raw.get("format"), "gender": raw.get("gender") if raw.get("gender") in {"male","female"} else None,
                "scope": raw.get("scope"), "competition": raw.get("competition"), "venue": raw.get("venue"),
                "ground_id": None, "scores": raw.get("scores"), "toss": None,
                "playing_xi": None, "squads": raw.get("squads"), "scorecard": raw.get("scorecard"),
                "series_slug": None, "match_slug": None,
                "verification": "SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED",
            }
        team1, team2 = raw.get("team1") or {}, raw.get("team2") or {}
        names = [team1.get("name"), team2.get("name")]
        if not all(isinstance(x, str) and x.strip() for x in names) or names[0].casefold() == names[1].casefold():
            raise ValueError("Two actual source teams required")
        state = str(raw.get("mchstate") or "").upper()
        status = "COMPLETED" if state in {"COMPLETE", "RESULT", "FINISHED"} else "LIVE" if state in {"LIVE", "INPROGRESS"} else "UPCOMING"
        identity = str(raw["id"])
        return {
            "id": f"cricbuzz:{identity}", "provider": self.provider, "provider_id": identity,
            "source": self.source, "source_url": None, "teams": names,
            "team_ids": [team1.get("id"), team2.get("id")],
            "start_utc": raw.get("start_time"), "end_utc": None,
            "status": status, "stage": state, "state": state,
            "status_text": raw.get("status"), "format": raw.get("type"),
            "provider_format": raw.get("type"), "gender": None, "scope": None,
            "competition": raw.get("srs"), "venue": raw.get("venue_name"),
            "ground_id": None, "scores": None, "toss": raw.get("toss"),
            "playing_xi": None, "squads": {"team1": team1.get("squad"), "team2": team2.get("squad")},
            "scorecard": None, "series_slug": None, "match_slug": None,
            "verification": "SOURCE_REPORTED_NOT_INDEPENDENTLY_VERIFIED",
        }
