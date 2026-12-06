"""Retired commercial provider compatibility interface. No credentials or network calls."""

class SportmonksCricketClient:
    is_live = False

    def __init__(self, *args, **kwargs):
        pass

    def get_livescores(self, *args, **kwargs):
        return []

    def get_fixture_details(self, *args, **kwargs):
        return {}

    def get_lineup(self, *args, **kwargs):
        return {"status": "UNVERIFIED", "playing_xi": {"home": [], "away": []}}

    def get_detailed_scorecard(self, *args, **kwargs):
        return {"status": "UNAVAILABLE", "data": None}
