"""Roanuz Fantasy Cricket API v5 Client.
Documentation: https://sports.dev.roanuz.com/v5/docs/fantasy-match-points-rest-api
Endpoints:
- GET /v5/cricket/{project_key}/fantasy-match-points/{match_key}/
- GET /v5/cricket/{project_key}/fantasy-match-credits/{match_key}/
Best Use: Real-time fantasy scoring calculation, dynamic fantasy leaderboards, and official credit valuations.
"""

import os
import requests
from typing import Dict, Any, List, Optional


ROANUZ_BASE_URL = "https://api.sports.roanuz.com/v5/cricket"


class RoanuzFantasyClient:
    def __init__(self, project_key: Optional[str] = None, api_key: Optional[str] = None):
        self.project_key = project_key or os.getenv("ROANUZ_PROJECT_KEY", "fantasy_app")
        self.api_key = api_key or os.getenv("ROANUZ_API_KEY")
        self.base_url = f"{ROANUZ_BASE_URL}/{self.project_key}"
        self.is_live = bool(self.api_key and self.api_key.strip() and self.api_key != "MOCK_KEY")

    def _headers(self) -> Dict[str, str]:
        return {
            "rs-token": self.api_key or "",
            "Content-Type": "application/json"
        }

    def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Sends authenticated request to Roanuz Fantasy API."""
        if not self.is_live:
            return {"status": "offline_mode", "data": None}

        try:
            url = f"{self.base_url}/{endpoint.lstrip('/')}"
            res = requests.get(url, headers=self._headers(), params=params, timeout=12)
            res.raise_for_status()
            data = res.json()
            if data.get("status_code") == 200 and isinstance(data.get("data"), dict):
                return data["data"]
            return {"status": "PROVIDER_RESPONSE_UNVERIFIED", "data": None}
        except Exception as e:
            return {"status": "error", "error": type(e).__name__, "data": None}

    def get_fantasy_match_points(self, match_key: str, rule_set: str = "standard_t20") -> Dict[str, Any]:
        """Retrieves real-time official fantasy points computed for every player in the match."""
        if self.is_live:
            res = self._get(f"fantasy-match-points/{match_key}/", {"rule_set": rule_set})
            if res:
                return res
        return {"status": "UNAVAILABLE", "data": None}

    def get_fantasy_match_credits(self, match_key: str) -> Dict[str, Any]:
        """Retrieves player credit pricing and official fantasy role assignments."""
        if self.is_live:
            res = self._get(f"fantasy-match-credits/{match_key}/")
            if res:
                return res
        return {"status": "UNAVAILABLE", "data": None}
