"""Provider clients returning bounded, source-labelled cricket payloads.

External libraries are pinned in pyproject.toml. No method invents matches,
players, toss, XI or statistics; unavailable fields remain null.
"""
from .espn import ESPNCricinfoClient
from .cricbuzz import CricbuzzClient
from .data_hub import UnifiedCricketDataHub

__all__ = ["ESPNCricinfoClient", "CricbuzzClient", "UnifiedCricketDataHub"]
