"""
Cricsheet historical data ingestion pipeline for DISHA 1.1.

Adapts XIthSense ingestion patterns (MIT licensed) to DISHA's S3 warehouse:
- Cricsheet JSON match parser (match types, bowler types, phases, deliveries)
- Idempotent ingestion from zip/directory source
- Normalized Parquet output to S3 warehouse (matches, players, deliveries, dismissals, squads, toss)
- Deduplication by match ID
- Source provenance tracking

Upstream patterns adapted from:
- XIthSense ingestion/parser.py (MIT)
- XIthSense ingestion/loader.py (MIT)
- Cricket-Intelligence-Lab canonical registry and wicket parsing patterns (MIT),
  packages/etl/cil_etl/parse.py, blob 01b9deb0940d3eae1aa36bc2124aa2e6c9107dfa
- XIthSense ingestion/fantasy_points.py (MIT) → already in xithsense_integration.py

Cricsheet data license: ODC-By 1.0 (attribution required)
"""

from __future__ import annotations

import json
import logging
import uuid
import zipfile
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

from .s3_warehouse import S3CricketWarehouse, get_s3_warehouse
from .provenance import unverified_provenance

logger = logging.getLogger(__name__)

# Cricsheet match type mapping (adapted from XIthSense ingestion/parser.py)
SUPPORTED_MATCH_TYPES = {
    "T20", "ODI", "Test", "IT20", "IPL", "BBL", "PSL", "CPL", "WPL",
    "NTB", "CCH", "ODM", "MDM", "WTB", "WOD", "IPT",
}

EVENT_LEAGUE_MAP = {
    "indian premier league": "IPL",
    "big bash league": "BBL",
    "pakistan super league": "PSL",
    "caribbean premier league": "CPL",
    "women's premier league": "WPL",
}

T20_TYPES = {"T20", "IT20", "IPL", "BBL", "PSL", "CPL", "WPL"}

BOWLER_TYPE_MAP = [
    ("left-arm fast", "pace_left"), ("left-arm medium", "pace_left"),
    ("right-arm fast", "pace_right"), ("right-arm medium", "pace_right"),
    ("offbreak", "spin_off"), ("off-break", "spin_off"), ("off-spin", "spin_off"),
    ("chinaman", "spin_wrist"), ("left-arm wrist", "spin_wrist"),
    ("slow left-arm orthodox", "spin_left"),
    ("legbreak", "spin_wrist"),
]


def get_bowler_type(bowling_style: Optional[str]) -> Optional[str]:
    if not bowling_style:
        return None
    s = bowling_style.lower()
    for k, v in BOWLER_TYPE_MAP:
        if k in s:
            return v
    return "pace_right"


def normalise_match_type(info: dict) -> str:
    mt = info.get("match_type", "T20")
    event = info.get("event")
    name = (event.get("name") if isinstance(event, dict) else event) or ""
    for k, v in EVENT_LEAGUE_MAP.items():
        if k in name.lower():
            return v
    return mt


def phase_of(over_num: int, match_type: str) -> str:
    if match_type in T20_TYPES:
        return "powerplay" if over_num < 6 else "middle" if over_num < 15 else "death"
    if match_type in ("ODI", "WOD", "ODM"):
        return "powerplay" if over_num < 10 else "middle" if over_num < 40 else "death"
    return "middle"


@dataclass
class IngestReport:
    files_seen: int = 0
    ingested: int = 0
    skipped: int = 0
    errors: int = 0
    deliveries: int = 0
    matches: int = 0
    players: int = 0
    error_samples: List[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {
            "files_seen": self.files_seen,
            "ingested": self.ingested,
            "skipped": self.skipped,
            "errors": self.errors,
            "deliveries": self.deliveries,
            "matches": self.matches,
            "players": self.players,
            "error_samples": self.error_samples,
        }


class CricsheetMatchParser:
    """Parse a single Cricsheet JSON match file into normalized records."""

    def __init__(self, match_data: dict, source_file: str):
        self.data = match_data
        self.source_file = source_file
        self.info = match_data.get("info", {})
        self.match_id = str(self.info.get("match_id") or Path(source_file).stem)
        self.innings = match_data.get("innings", [])

    def parse(self) -> dict:
        """Parse match into normalized record dicts."""
        match_record = self._parse_match()
        player_records = self._parse_players()
        delivery_records = self._parse_deliveries()
        squad_records = self._parse_squads()
        toss_record = self._parse_toss()

        return {
            "match": match_record,
            "players": player_records,
            "deliveries": delivery_records,
            "squads": squad_records,
            "toss": toss_record,
            "source_file": self.source_file,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }

    def _parse_match(self) -> dict:
        outcome = self.info.get("outcome", {})
        overs = self.info.get("overs")
        if isinstance(overs, dict):
            overs = overs.get("overs_per_innings")
        return {
            "match_id": self.match_id,
            "match_type": normalise_match_type(self.info),
            "format": overs,
            "gender": self.info.get("gender", "male"),
            "team_type": "international" if self.info.get("match_type") in ("T20", "ODI", "Test") else "domestic",
            "venue_name": self.info.get("venue", ""),
            "venue_city": self.info.get("city", ""),
            "team_a": self.info.get("teams", ["", ""])[0] if len(self.info.get("teams", [])) > 0 else "",
            "team_b": self.info.get("teams", ["", ""])[1] if len(self.info.get("teams", [])) > 1 else "",
            "toss_winner": self.info.get("toss", {}).get("winner", ""),
            "toss_decision": self.info.get("toss", {}).get("decision", ""),
            "match_winner": outcome.get("winner", ""),
            "win_by_runs": (outcome.get("by") or {}).get("runs", outcome.get("runs")),
            "win_by_wickets": (outcome.get("by") or {}).get("wickets", outcome.get("wickets")),
            "player_of_match": self.info.get("player_of_match", outcome.get("player_of_match", [])),
            "season": self.info.get("season", ""),
            "event_name": self.info.get("event", {}).get("name", "") if isinstance(self.info.get("event"), dict) else "",
            "match_date": self.info.get("dates", [""])[0] if self.info.get("dates") else "",
            "balls_per_over": self.info.get("balls_per_over"),
            "data_version": self.info.get("revision", ""),
            "status": "complete",
            "playing_xi_confirmed": True,
            "source": "cricsheet",
        }

    def _parse_players(self) -> list:
        players = []
        players_info = self.info.get("players", {})
        registry = (self.info.get("registry") or {}).get("people") or {}

        for team_name, player_list in players_info.items():
            for player_name in player_list:
                reg_id = registry.get(player_name, "") if isinstance(registry, dict) else ""
                players.append({
                    "player_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"cricsheet:{player_name}:{team_name}")),
                    "cricsheet_key": player_name,
                    "full_name": player_name,
                    "team": team_name,
                    "role": "",  # Cricsheet JSON doesn't carry roles; inferred later
                    "cricsheet_id": str(reg_id),
                    "batting_style": "",
                    "bowling_style": "",
                    "nationality": "",
                    "source": "cricsheet",
                })
        return players

    def _parse_deliveries(self) -> list:
        deliveries = []
        for innings_idx, innings in enumerate(self.innings):
            innings_num = innings.get("innings_number", innings_idx + 1)
            batting_team = innings.get("team", "")
            bowling_team = ""
            # Find bowling team (the other team)
            teams = self.info.get("teams", ["", ""])
            bowling_team = teams[1] if teams[0] == batting_team else teams[0]

            overs = innings.get("overs", [])
            for over in overs:
                over_num = over.get("over", 0)
                for ball_seq, delivery in enumerate(over.get("deliveries", [])):
                    batter = delivery.get("batter", "")
                    bowler = delivery.get("bowler", "")
                    non_striker = delivery.get("non_striker", "")
                    runs = delivery.get("runs", {})
                    runs_batter = runs.get("batter", 0)
                    runs_extras = runs.get("extras", 0)
                    runs_total = runs.get("total", 0)

                    # Extras
                    extras = delivery.get("extras", {})
                    is_wide = "wides" in extras
                    is_no_ball = "noballs" in extras
                    is_bye = "byes" in extras
                    is_leg_bye = "legbyes" in extras
                    extra_wides = extras.get("wides", 0)
                    extra_no_balls = extras.get("noballs", 0)
                    extra_byes = extras.get("byes", 0)
                    extra_leg_byes = extras.get("legbyes", 0)

                    # Modern Cricsheet JSON records a list of dismissals.
                    # Legacy normalized columns represent the first event;
                    # the full event list is retained in the raw archive.
                    wickets = delivery.get("wickets") or []
                    wicket = wickets[0] if wickets else (delivery.get("wicket") or {})
                    is_wicket = bool(wicket)
                    wicket_player_out = wicket.get("player_out", "")
                    wicket_kind = wicket.get("kind", "")
                    wicket_fielder = wicket.get("fielders", [{}])[0].get("name", "") if wicket.get("fielders") else ""

                    # Powerplay / phase
                    phase = phase_of(over_num, self.info.get("match_type", "T20"))
                    is_powerplay = phase == "powerplay"

                    deliveries.append({
                        "delivery_id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"cricsheet:{self.match_id}:{innings_num}:{over_num}:{ball_seq}")),
                        "match_id": self.match_id,
                        "innings_number": innings_num,
                        "over_number": over_num,
                        "ball_seq": ball_seq,
                        "ball_number": float(over_num) + (ball_seq + 1) / 10.0,
                        "batter": batter,
                        "bowler": bowler,
                        "non_striker": non_striker,
                        "runs_batter": runs_batter,
                        "runs_extras": runs_extras,
                        "runs_total": runs_total,
                        "is_wide": is_wide,
                        "is_no_ball": is_no_ball,
                        "is_bye": is_bye,
                        "is_leg_bye": is_leg_bye,
                        "extra_wides": extra_wides,
                        "extra_no_balls": extra_no_balls,
                        "extra_byes": extra_byes,
                        "extra_leg_byes": extra_leg_byes,
                        "is_wicket": is_wicket,
                        "wicket_player_out": wicket_player_out,
                        "wicket_kind": wicket_kind,
                        "wicket_fielder": wicket_fielder,
                        "is_powerplay": is_powerplay,
                        "phase": phase,
                        "batting_team": batting_team,
                        "bowling_team": bowling_team,
                        "source": "cricsheet",
                    })
        return deliveries

    def _parse_squads(self) -> list:
        squads = []
        players_info = self.info.get("players", {})
        for team_name, player_list in players_info.items():
            for idx, player_name in enumerate(player_list):
                squads.append({
                    "match_id": self.match_id,
                    "player_name": player_name,
                    "team": team_name,
                    "batting_position": idx + 1,
                    "is_playing": True,
                    "source": "cricsheet",
                })
        return squads

    def _parse_toss(self) -> dict:
        toss = self.info.get("toss", {})
        return {
            "match_id": self.match_id,
            "winner": toss.get("winner", ""),
            "decision": toss.get("decision", ""),
            "source": "cricsheet",
        }


class CricsheetIngestor:
    """Ingest Cricsheet matches from zip/directory into S3 warehouse."""

    def __init__(self, warehouse: Optional[S3CricketWarehouse] = None):
        self.warehouse = warehouse or get_s3_warehouse()
        self.report = IngestReport()
        self._seen_match_ids: Set[str] = set()

    def ingest_source(self, source: str, competition: str = "cricsheet") -> IngestReport:
        """Ingest all matches from a zip file or directory."""
        src = Path(source)
        people: Dict[str, dict] = {}

        if src.suffix == ".zip":
            extract_dir = src.parent / src.stem
            extract_dir.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(src) as zf:
                zf.extractall(extract_dir)
            src = extract_dir

        if not src.exists():
            raise FileNotFoundError(f"Source not found: {source}")

        people_file = src / "people.json"
        if people_file.exists():
            people = json.loads(people_file.read_text(encoding="utf-8"))

        files = sorted(p for p in src.glob("**/*.json") if p.name not in ("people.json", "fixtures.json"))
        self.report.files_seen = len(files)

        for fpath in files:
            try:
                if self._ingest_file(fpath, competition, people):
                    self.report.ingested += 1
            except Exception as exc:
                self.report.errors += 1
                self.report.error_samples.append(f"{fpath.name}: {exc}")
                logger.error("Failed to ingest %s: %s", fpath, exc)

        return self.report

    def _ingest_file(self, fpath: Path, competition: str, people: dict) -> bool:
        try:
            with open(fpath, "r", encoding="utf-8") as f:
                match_data = json.load(f)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            self.report.skipped += 1
            logger.debug("Skipping invalid JSON: %s (%s)", fpath.name, exc)
            return False

        # Validate this is a Cricsheet match JSON (must be a dict with 'info' and 'innings')
        if not isinstance(match_data, dict):
            self.report.skipped += 1
            logger.debug("Skipping non-dict JSON: %s", fpath.name)
            return False

        info = match_data.get("info")
        innings = match_data.get("innings")

        if not isinstance(info, dict) or not isinstance(innings, list):
            self.report.skipped += 1
            logger.debug("Skipping non-match JSON (no info/innings): %s", fpath.name)
            return False

        match_id = str(info.get("match_id") or fpath.stem)

        # Deduplication
        if match_id in self._seen_match_ids:
            self.report.skipped += 1
            return False

        # Parse
        parser = CricsheetMatchParser(match_data, str(fpath))
        parsed = parser.parse()

        # Raw storage (JSON)
        match_date = info.get("dates", [""])[0] if info.get("dates") else ""
        year = match_date[:4] if match_date else "unknown"
        self.warehouse.put_raw(
            "cricsheet", competition, year, match_date,
            f"{match_id}.json",
            json.dumps(match_data, default=str).encode("utf-8"),
            content_type="application/json",
        )

        # Normalized storage (Parquet)
        self._store_normalized(parsed, competition, year, match_date)
        self._seen_match_ids.add(match_id)

        self.report.matches += 1
        self.report.players += len(parsed["players"])
        self.report.deliveries += len(parsed["deliveries"])
        return True

    def _store_normalized(self, parsed: dict, competition: str, year: str, match_date: str) -> None:
        """Write normalized records to S3 as Parquet."""
        match_record = parsed["match"]
        player_records = parsed["players"]
        delivery_records = parsed["deliveries"]
        squad_records = parsed["squads"]
        toss_record = parsed["toss"]

        # Matches table
        if match_record:
            df = pd.DataFrame([match_record])
            table = pa.Table.from_pandas(df)
            buf = pa.BufferOutputStream()
            pq.write_table(table, buf)
            self.warehouse.put_normalized(
                "matches", competition, year, match_date,
                f"{match_record['match_id']}.parquet",
                buf.getvalue().to_pybytes(),
            )

        # Players table
        if player_records:
            df = pd.DataFrame(player_records)
            table = pa.Table.from_pandas(df)
            buf = pa.BufferOutputStream()
            pq.write_table(table, buf)
            self.warehouse.put_normalized(
                "players", competition, year, match_date,
                f"{parsed['match']['match_id']}.parquet",
                buf.getvalue().to_pybytes(),
            )

        # Deliveries table
        if delivery_records:
            df = pd.DataFrame(delivery_records)
            table = pa.Table.from_pandas(df)
            buf = pa.BufferOutputStream()
            pq.write_table(table, buf)
            self.warehouse.put_normalized(
                "deliveries", competition, year, match_date,
                f"{parsed['match']['match_id']}.parquet",
                buf.getvalue().to_pybytes(),
            )

        # Squads table
        if squad_records:
            df = pd.DataFrame(squad_records)
            table = pa.Table.from_pandas(df)
            buf = pa.BufferOutputStream()
            pq.write_table(table, buf)
            self.warehouse.put_normalized(
                "squads", competition, year, match_date,
                f"{parsed['match']['match_id']}.parquet",
                buf.getvalue().to_pybytes(),
            )

        # Toss table
        if toss_record:
            df = pd.DataFrame([toss_record])
            table = pa.Table.from_pandas(df)
            buf = pa.BufferOutputStream()
            pq.write_table(table, buf)
            self.warehouse.put_normalized(
                "toss", competition, year, match_date,
                f"{parsed['match']['match_id']}.parquet",
                buf.getvalue().to_pybytes(),
            )


# =========================================================================
# Module-level accessor
# =========================================================================

_ingestor_instance: Optional[CricsheetIngestor] = None
_ingestor_lock = __import__("threading").Lock()


def get_cricsheet_ingestor() -> CricsheetIngestor:
    global _ingestor_instance
    with _ingestor_lock:
        if _ingestor_instance is None:
            _ingestor_instance = CricsheetIngestor()
        return _ingestor_instance


__all__ = [
    "CricsheetMatchParser", "CricsheetIngestor", "IngestReport",
    "get_bowler_type", "normalise_match_type", "phase_of",
    "get_cricsheet_ingestor",
    "SUPPORTED_MATCH_TYPES",
]
