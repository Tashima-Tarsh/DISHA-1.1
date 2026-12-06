"""Roanuz Cricket Match API v5 Client.
Documentation: https://sports.prod.roanuz.com/v5/docs/match-rest-api
Endpoints:
- GET /v5/cricket/{project_key}/matches/
- GET /v5/cricket/{project_key}/match/{match_key}/
- GET /v5/cricket/{project_key}/match/{match_key}/ball-by-ball/
- GET /v5/cricket/{project_key}/tournament/{tournament_key}/fixtures/
Best Use: Real-time live match intelligence, micro ball-by-ball event telemetry, toss decisions, and venue status.
"""

import os
import requests
from typing import Dict, Any, List, Optional
from datetime import datetime


ROANUZ_BASE_URL = "https://api.sports.roanuz.com/v5/cricket"


class RoanuzCricketClient:
    def __init__(self, project_key: Optional[str] = None, api_key: Optional[str] = None):
        self.project_key = project_key or os.getenv("ROANUZ_PROJECT_KEY", "cricket_app")
        self.api_key = api_key or os.getenv("ROANUZ_API_KEY")
        self.base_url = f"{ROANUZ_BASE_URL}/{self.project_key}"
        self.is_live = bool(self.api_key and self.api_key.strip() and self.api_key != "MOCK_KEY")

    def _headers(self) -> Dict[str, str]:
        return {
            "rs-token": self.api_key or "",
            "Content-Type": "application/json"
        }

    def _get(self, endpoint: str, params: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Sends authenticated request to Roanuz Cricket API v5."""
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

    def get_matches(self) -> List[Dict[str, Any]]:
        """Retrieves list of tournament and live matches."""
        if self.is_live:
            res = self._get("matches/")
            if "matches" in res:
                return res["matches"]
        return []

    def get_match_intelligence(self, match_key: str) -> Dict[str, Any]:
        """Retrieves real-time match state, toss, venue, and current over status."""
        if self.is_live:
            res = self._get(f"match/{match_key}/")
            if res:
                return res
        return {"status": "UNAVAILABLE", "data": None}

    def get_ball_by_ball(self, match_key: str, over_key: Optional[str] = None) -> Dict[str, Any]:
        """Retrieves real-time ball-by-ball micro telemetry."""
        if self.is_live:
            endpoint = f"match/{match_key}/ball-by-ball/"
            if over_key:
                endpoint += f"{over_key}/"
            res = self._get(endpoint)
            if res:
                return res
        return {"status": "UNAVAILABLE", "data": None}
