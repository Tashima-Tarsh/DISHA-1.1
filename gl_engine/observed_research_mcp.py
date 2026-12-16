"""Optional local historical-evidence MCP, backed only by explicit Cricsheet archives.

Set DISHA_OBSERVED_ARCHIVE to a Cricsheet ZIP. This does not expose arbitrary SQL,
external odds, live-provider observations, or predictive certification.
"""
import json
import os
from pathlib import Path
import zipfile

from .observed_analytics import chase_states, observed_player_statistics, similar_chases

_ARCHIVE = None
_DOCUMENTS = None


def _documents():
    global _ARCHIVE, _DOCUMENTS
    configured = os.environ.get("DISHA_OBSERVED_ARCHIVE", "")
    archive = Path(configured).resolve() if configured else None
    if archive is None or not archive.is_file() or archive.suffix.lower() != ".zip":
        raise RuntimeError("Configure DISHA_OBSERVED_ARCHIVE to an existing Cricsheet ZIP")
    if archive != _ARCHIVE:
        with zipfile.ZipFile(archive) as source:
            documents = {}
            total = 0
            for member in source.infolist():
                if member.is_dir() or not member.filename.endswith(".json") or Path(member.filename).name != member.filename:
                    continue
                if member.file_size > 2_000_000:
                    raise ValueError("Oversized scorecard")
                total += member.file_size
                if total > 500_000_000:
                    raise ValueError("Archive exceeds evidence budget")
                match_id = Path(member.filename).stem
                if match_id in documents:
                    raise ValueError("Duplicate match identity")
                documents[match_id] = json.loads(source.read(member))
        _ARCHIVE, _DOCUMENTS = archive, documents
    return _DOCUMENTS


def create_server():
    from mcp.server.fastmcp import FastMCP
    app = FastMCP("DISHA Observed Historical Analytics")

    @app.tool()
    def cricket_observed_players(before: str, gender: str, format: str,
                                 competition: str | None = None, player_id: str | None = None) -> dict:
        """Observed cutoff-safe player aggregates from an explicit Cricsheet ZIP."""
        if format not in {"T20", "ODI", "T10"} or gender not in {"male", "female"}:
            raise ValueError("Explicit supported gender and format required")
        result = observed_player_statistics(_documents(), before=before, gender=gender,
                                            match_format=format, competition=competition)
        if player_id is not None:
            if not player_id or len(player_id) > 64:
                raise ValueError("Invalid canonical player ID")
            result = {**result, "players": {player_id: result["players"][player_id]} if player_id in result["players"] else {}}
        return result

    @app.tool()
    def cricket_similar_chases(before: str, gender: str, format: str,
                               runs_needed: int, balls_remaining: int, wickets_in_hand: int,
                               runs_tolerance: int = 10, balls_tolerance: int = 6,
                               wickets_tolerance: int = 1, limit: int = 100,
                               competition: str | None = None) -> dict:
        """Find observed comparable chase states; dependent states are not forecasts."""
        if format not in {"T20", "ODI", "T10"} or gender not in {"male", "female"}:
            raise ValueError("Explicit supported gender and format required")
        states = chase_states(_documents(), before=before, match_format=format,
                              gender=gender, competition=competition)
        result = similar_chases(states, runs_needed=runs_needed, balls_remaining=balls_remaining,
                                wickets_in_hand=wickets_in_hand, runs_tolerance=runs_tolerance,
                                balls_tolerance=balls_tolerance, wickets_tolerance=wickets_tolerance,
                                limit=limit, before=before)
        return {**result, "before": before, "attribution": "Cricsheet / Stephen Rushe; ODC-BY-1.0"}

    return app


if __name__ == "__main__":
    create_server().run(transport="stdio")
