"""Retired commercial provider compatibility interface. No credentials or network calls."""

class CricketDataClient:
    is_live = False

    def __init__(self, *args, **kwargs):
        pass

    def get_current_matches(self, *args, **kwargs):
        return []

    def get_match_info(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}

    def get_match_squad(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}

    def get_match_scorecard(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}
