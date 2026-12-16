"""SportScore documented public REST adapter for cricket fixtures and results.

Requires visible "Powered by SportScore" attribution with the provider link.
Does not infer scorecards, playing XI, toss, venue or match format when absent.
"""
from datetime import date
import os
import re

import requests

from .canonical_provider import BaseCanonicalAdapter


class SportScoreAdapter(BaseCanonicalAdapter):
    BASE = "https://sportscore.com"
    SPEC = "https://sportscore.com/developers/openapi.yaml"

    def __init__(self, timeout_seconds=8.0, max_retries=2, session=None):
        super().__init__("sportscore", timeout_seconds, max_retries)
        self.session = session or requests.Session()
        self.key = os.environ.get("SPORTSCORE_API_KEY", "")
        self.is_configured = True  # documented anonymous access

    def load_credentials(self):
        return True

    @staticmethod
    def _day(value):
        if value is None:
            return None
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError("Fixture date must be ISO YYYY-MM-DD")
        return value

    def _request(self, path, params):
        headers = {"User-Agent": "DISHA-Research/1.1", "Accept": "application/json"}
        if self.key:
            headers["X-Api-Key"] = self.key
        response = self.session.get(self.BASE + path, params=params, headers=headers,
                                    timeout=self.timeout_seconds)
        response.raise_for_status()
        document = response.json()
        if not isinstance(document, dict):
            raise ValueError("SportScore response must be a JSON object")
        return document

    @staticmethod
    def _fixture(row):
        if not isinstance(row, dict) or not row.get("home") or not row.get("away"):
            raise ValueError("SportScore fixture team fields required")
        path = row.get("url", "")
        if not isinstance(path, str) or not path.startswith("/cricket/match/"):
            raise ValueError("Invalid SportScore cricket fixture reference")
        slug = path.strip("/").split("/")[-1]
        if not re.fullmatch(r"[a-z0-9-]+", slug):
            raise ValueError("Invalid SportScore match slug")
        return {
            "provider": "sportscore", "provider_fixture_id": slug,
            "provider_url": "https://sportscore.com" + path,
            "home_team": row["home"], "away_team": row["away"],
            "home_score": row.get("home_score") if row.get("home_score") not in (None, "", "-") else None,
            "away_score": row.get("away_score") if row.get("away_score") not in (None, "", "-") else None,
            "status": row.get("status", "UNKNOWN").upper(),
            "start_time_utc": row.get("time"),
            "competition": row.get("competition"),
            "competition_slug": row.get("competition_slug"),
            "country": row.get("country"),
            "coverage_mlive": row.get("coverage_mlive"),
            "venue_name": None, "match_format": None, "gender": None,
            "squads": None, "playing_xi": None, "toss": None, "scorecard": None,
            "attribution": "Powered by SportScore — https://sportscore.com/",
        }

    def fixtures(self, day=None, competition=None, team=None, status=None, limit=100):
        self._day(day)
        if type(limit) is not int or not 1 <= limit <= 200:
            raise ValueError("SportScore fixture limit must be 1-200")
        if status is not None and status not in {"live", "finished", "upcoming"}:
            raise ValueError("Unsupported fixture status")
        def request():
            document = self._request("/api/v1/fixtures/", {
                "sport": "cricket", "date": day, "competition": competition,
                "team": team, "status": status, "limit": limit})
            matches = document.get("matches")
            if not isinstance(matches, list):
                raise ValueError("SportScore fixture list missing")
            records = [self._fixture(row) for row in matches]
            return {"status": "WORKING_VERIFIED", "provider": self.name,
                    "date": document.get("date", day), "count": len(records),
                    "records": records, "attribution": "Powered by SportScore — https://sportscore.com/",
                    "authorization": "ANONYMOUS" if not self.key else "X_API_KEY",
                    "missing_fields": ["venue_name", "match_format", "gender", "squads", "playing_xi", "toss", "scorecard"],
                    "api_reference": self.SPEC}
        return self.execute_with_resilience(request)

    def discover_fixtures(self):
        return self.fixtures(limit=50)

    def get_playing_xi(self, fixture_id):
        return None

    def health(self, status="UNAVAILABLE", count=0):
        return {"status": status, "count": count, "provider": self.name,
                "configured": True, "authorization": "ANONYMOUS" if not self.key else "X_API_KEY"}
