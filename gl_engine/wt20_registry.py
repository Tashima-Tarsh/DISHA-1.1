"""Retired fixed player registry; no embedded players or fabricated split windows."""
from typing import Any

class WT20PlayerRegistry:
    def get_all_players(self):
        return []

    def get_player_by_id(self, player_id: str):
        return None

    def get_player_by_cricsheet_name(self, cricsheet_name: str):
        return None

    def get_player_split_windows(self, player_id: str):
        raise KeyError("Explicit observed historical evidence required")

    def get_player_id_or_default(self, player_id: str):
        raise KeyError("Unknown player; no default identity")

def get_wt20_registry():
    return WT20PlayerRegistry()
