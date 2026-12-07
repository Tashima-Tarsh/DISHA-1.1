"""Capability 1: cricket-fixture-research
Retrieve upcoming matches, venues and formats.
"""
from typing import Dict, Any

class CricketFixtureResearch:
    def __init__(self, match_data: Dict[str, Any]):
        self.match_info = match_data.get("match_info", {})
        
    def execute(self) -> Dict[str, Any]:
        venue = self.match_info.get("venue", {})
        v_name = venue.get("name")
        b_dims = venue.get("boundary_dimensions")
        
        return {
            "capability": "cricket-fixture-research",
            "series": self.match_info.get("series"),
            "match": self.match_info.get("match", self.match_info.get("name")),
            "format": self.match_info.get("format"),
            "venue_name": v_name,
            "city": venue.get("city"),
            "ground_dimensions": b_dims,
            "status": self.match_info.get("status"),
            "research_notes": self.match_info.get("research_notes")
        }
