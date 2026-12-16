"""Authorized Sportmonks Cricket v2 fixture adapter.

No account or subscription is created by this integration. A configured token is
required even for the documented free-plan competitions.
"""
import os

import requests

from .canonical_provider import BaseCanonicalAdapter


class SportmonksAdapter(BaseCanonicalAdapter):
    BASE = "https://cricket.sportmonks.com/api/v2.0"

    def __init__(self, timeout_seconds=8.0, max_retries=2, session=None):
        super().__init__("sportmonks", timeout_seconds, max_retries)
        self.session = session or requests.Session()
        self.token = os.environ.get("SPORTMONKS_API_TOKEN", "")
        self.is_configured = bool(self.token)

    def load_credentials(self):
        self.is_configured = bool(self.token)
        return self.is_configured

    def fixture(self, fixture_id, includes=("venue", "league", "localteam", "visitorteam", "tosswon", "lineup", "balls", "batting", "bowling", "runs")):
        if type(fixture_id) is not int or fixture_id <= 0:
            raise ValueError("Sportmonks fixture ID must be a positive integer")
        allowed = {"venue", "stage", "season", "league", "visitorteam", "localteam", "scoreboards", "firstumpire", "secondumpire", "referee", "manofseries", "manofmatch", "tosswon", "lineup", "balls", "batting", "bowling", "runs"}
        if not includes or len(includes) > 10 or set(includes) - allowed:
            raise ValueError("Unsupported Sportmonks include contract")
        if not self.is_configured:
            return {"status": "AUTHORIZATION_REQUIRED", "provider": self.name,
                    "required_environment": "SPORTMONKS_API_TOKEN",
                    "documented_free_competitions": ["Twenty20 International", "CSA T20 Challenge", "Big Bash League"],
                    "records": []}
        def request():
            response = self.session.get(f"{self.BASE}/fixtures/{fixture_id}",
                                        params={"api_token": self.token, "include": ",".join(includes)},
                                        timeout=self.timeout_seconds)
            response.raise_for_status()
            document = response.json()
            data = document.get("data") if isinstance(document, dict) else None
            if not isinstance(data, dict) or type(data.get("id")) is not int:
                raise ValueError("Sportmonks fixture response invalid")
            return {"status": "WORKING_VERIFIED", "provider": self.name,
                    "record": self._normalize(data), "authorization": "CONFIGURED_API_TOKEN",
                    "source": "https://docs.sportmonks.com/v2/cricket-api/our-api/fixtures/get-fixture-by-id"}
        return self.execute_with_resilience(request)

    @staticmethod
    def _normalize(data):
        lineup = data.get("lineup")
        return {"provider": "sportmonks", "provider_fixture_id": str(data["id"]),
                "competition": (data.get("league") or {}).get("name"),
                "start_time_utc": data.get("starting_at"), "match_format": data.get("type"),
                "status": data.get("status"), "result": data.get("note"),
                "home_team_id": data.get("localteam_id"), "away_team_id": data.get("visitorteam_id"),
                "home_team": (data.get("localteam") or {}).get("name"),
                "away_team": (data.get("visitorteam") or {}).get("name"),
                "venue": (data.get("venue") or {}).get("name"),
                "toss": {"winner_team_id": data.get("toss_won_team_id"), "decision": data.get("elected"),
                         "winner": (data.get("tosswon") or {}).get("name")},
                "playing_xi": lineup if isinstance(lineup, list) and lineup else None,
                "playing_xi_verified": False,
                "ball_by_ball": data.get("balls") if isinstance(data.get("balls"), list) else None,
                "batting_scoreboards": data.get("batting") if isinstance(data.get("batting"), list) else None,
                "bowling_scoreboards": data.get("bowling") if isinstance(data.get("bowling"), list) else None,
                "source_fields_not_inferred": True}

    def discover_fixtures(self):
        return {"status": "AUTHORIZATION_REQUIRED" if not self.is_configured else "IMPLEMENTED_TEST_PENDING",
                "error": "Use an authorized fixture ID; fixture discovery is not promoted to live XI verification"}

    def get_playing_xi(self, fixture_id):
        result = self.fixture(fixture_id, ("lineup",))
        if result.get("status") != "WORKING_VERIFIED":
            return None
        return result["record"]["playing_xi"]
