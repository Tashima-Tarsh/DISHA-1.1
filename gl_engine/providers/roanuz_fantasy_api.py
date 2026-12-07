"""Retired commercial provider compatibility interface. No credentials or network calls."""

class RoanuzFantasyClient:
    is_live = False

    def __init__(self, *args, **kwargs):
        pass

    def get_fantasy_match_points(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}

    def get_fantasy_match_credits(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}
