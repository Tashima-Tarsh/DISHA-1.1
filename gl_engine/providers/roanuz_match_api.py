"""Retired commercial provider compatibility interface. No credentials or network calls."""

class RoanuzCricketClient:
    is_live = False

    def __init__(self, *args, **kwargs):
        pass

    def get_matches(self, *args, **kwargs):
        return []

    def get_match_intelligence(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}

    def get_ball_by_ball(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}
