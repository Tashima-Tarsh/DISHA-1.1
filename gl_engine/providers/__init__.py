"""Provider clients returning bounded, source-labelled cricket payloads.

External libraries are pinned in pyproject.toml. No method invents matches,
players, toss, XI or statistics; unavailable fields remain null.
"""
from .espn import ESPNCricinfoClient
from .cricbuzz import CricbuzzClient

__all__ = ["ESPNCricinfoClient", "CricbuzzClient", "UnifiedCricketDataHub"]


def __getattr__(name):
    if name == "UnifiedCricketDataHub":
        from .data_hub import UnifiedCricketDataHub
        return UnifiedCricketDataHub
    raise AttributeError(name)
