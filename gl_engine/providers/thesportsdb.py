"""Bounded TheSportsDB cricket competition metadata adapter.

This provider supplements league metadata only. It is not a fixture, scorecard,
playing-XI or toss source unless those capabilities are separately evidenced.
"""
import os
from typing import Any

import requests

from .canonical_provider import BaseCanonicalAdapter


class TheSportsDBAdapter(BaseCanonicalAdapter):
    def __init__(self, timeout_seconds=5.0, max_retries=2, session=None, allow_test_key=False):
        super().__init__("thesportsdb", timeout_seconds, max_retries)
        self.session = session or requests.Session()
        self.allow_test_key = allow_test_key
        self.key = os.environ.get("THESPORTSDB_API_KEY", "")
        if self.allow_test_key and os.environ.get("DISHA_ALLOW_THESPORTSDB_TEST_KEY") == "1":
            self.key = self.key or "123"
        self.is_configured = bool(self.key)

    def load_credentials(self):
        self.is_configured = bool(self.key)
        return self.is_configured

    def _get(self, operation, params):
        if not self.is_configured:
            return {"status": "AUTHORIZATION_REQUIRED", "records": []}
        response = self.session.get(
            f"https://www.thesportsdb.com/api/v1/json/{self.key}/{operation}",
            params=params, timeout=self.timeout_seconds)
        response.raise_for_status()
        document = response.json()
        if not isinstance(document, dict):
            raise ValueError("TheSportsDB response must be a JSON object")
        return document

    def cricket_competitions(self):
        """Return actual cricket league records, without inferred fixtures or squads."""
        def request():
            document = self._get("search_all_leagues.php", {"s": "Cricket"})
            if document.get("status") == "AUTHORIZATION_REQUIRED":
                return document
            records = document.get("countries") or []
            if not isinstance(records, list) or any(not isinstance(row, dict) for row in records):
                raise ValueError("Invalid TheSportsDB league response")
            normalized = []
            for row in records:
                if row.get("strSport") != "Cricket" or not row.get("idLeague") or not row.get("strLeague"):
                    continue
                normalized.append({
                    "provider": self.name, "provider_competition_id": str(row["idLeague"]),
                    "name": row["strLeague"], "sport": "Cricket",
                    "country": row.get("strCountry"), "gender": row.get("strGender"),
                    "current_season": row.get("strCurrentSeason"),
                    "website": row.get("strWebsite") or None,
                    "description": row.get("strDescriptionEN") or None,
                    "evidence_scope": "COMPETITION_METADATA_ONLY",
                    "fixtures_supported": False, "playing_xi_supported": False,
                    "toss_supported": False, "scorecards_supported": False,
                })
            return {"status": "WORKING_VERIFIED" if normalized else "UPSTREAM_UNAVAILABLE",
                    "provider": self.name, "count": len(normalized), "records": normalized,
                    "authorization": "DOCUMENTED_TEST_KEY" if self.key == "123" else "CONFIGURED_API_KEY",
                    "test_key_production_use": False,
                    "source": "https://www.thesportsdb.com/api.php"}
        return self.execute_with_resilience(request)

    def discover_fixtures(self):
        return {"status": "UPSTREAM_UNAVAILABLE",
                "error": "Cricket fixture coverage is not verified; competition metadata only"}

    def get_playing_xi(self, fixture_id):
        return None

    def health(self, status="UNAVAILABLE", count=0):
        return {"status": status, "count": count, "configured": self.is_configured,
                "provider": self.name, "scope": "COMPETITION_METADATA_ONLY"}
