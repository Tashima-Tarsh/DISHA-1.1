"""
Cricsheet BBL/WBBL data loader.
Attempts to download real ball-by-ball CSV data from Cricsheet.org,
caches it locally. Missing historical data never becomes invented.
"""
import glob
import logging
import os
import time
import zipfile
from pathlib import Path
from typing import List, Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)

# Cricsheet Big Bash download endpoints (candidates; cricsheet.org changes paths)
CRICSHEET_URLS = [
    "https://cricsheet.org/downloads/bbl_csv.zip",
    "https://cricsheet.org/downloads/bbl.zip",
    "https://cricsheet.org/downloads/icsv_bbl.zip",
    "https://cricsheet.org/downloads/wbbl_csv.zip",
    "https://cricsheet.org/downloads/wbbl.zip",
]

DEFAULT_CACHE_DIR = Path.home() / ".bbl_wbbl_engine" / "cricsheet_cache"
REQUEST_TIMEOUT = 60
DOWNLOAD_RETRIES = 3
DOWNLOAD_BACKOFF = 2


class CricsheetLoader:
    def __init__(self, cache_dir: Optional[str | Path] = None):
        self.cache_dir = Path(cache_dir or DEFAULT_CACHE_DIR)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update(
            {"User-Agent": "BBLWBBLFantasyEngine/1.0 (educational)"}
        )

    def _download(self, url: str, dest: Path) -> bool:
        for attempt in range(1, DOWNLOAD_RETRIES + 1):
            try:
                logger.info("Downloading %s (attempt %d/%d)", url, attempt, DOWNLOAD_RETRIES)
                resp = self.session.get(url, timeout=REQUEST_TIMEOUT, stream=True)
                resp.raise_for_status()
                with open(dest, "wb") as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        if chunk:
                            f.write(chunk)
                logger.info("Saved %s (%d bytes)", dest, dest.stat().st_size)
                return True
            except Exception as exc:  # noqa: BLE001
                logger.warning("Download attempt %d failed: %s", attempt, exc)
                if attempt < DOWNLOAD_RETRIES:
                    time.sleep(DOWNLOAD_BACKOFF ** attempt)
        logger.error("Failed to download %s after %d attempts", url, DOWNLOAD_RETRIES)
        return False

    def fetch_zip(self, force_refresh: bool = False) -> Optional[Path]:
        zip_path = self.cache_dir / "bbl_wbbl.zip"
        if zip_path.exists() and not force_refresh:
            logger.info("Using cached Cricsheet data: %s", zip_path)
            return zip_path

        for url in CRICSHEET_URLS:
            if self._download(url, zip_path):
                return zip_path
            if zip_path.exists():
                zip_path.unlink(missing_ok=True)

        logger.error("All Cricsheet URLs failed; historical data unavailable")
        return None

    def extract_and_parse(self, zip_path: Path, max_matches: Optional[int] = None) -> pd.DataFrame:
        records: List[dict] = []
        extract_dir = self.cache_dir / "bbl_extracted"
        extract_dir.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(extract_dir)

        csv_files = sorted(glob.glob(str(extract_dir / "*.csv")))
        if max_matches:
            csv_files = csv_files[:max_matches]

        for csv_path in csv_files:
            try:
                match_records = self._parse_match_csv(csv_path)
                records.extend(match_records)
            except Exception as exc:  # noqa: BLE001
                logger.warning("Skipping %s: %s", csv_path, exc)

        if not records:
            return pd.DataFrame()

        df = pd.DataFrame(records)
        logger.info("Parsed %d ball-by-ball records from %d matches", len(df), len(csv_files))
        return df

    def _parse_match_csv(self, csv_path: str) -> List[dict]:
        """Parse a Cricsheet iCSV match file (version 1.9.0 format)."""
        records: List[dict] = []
        match_id = None
        date = None
        teams: List[str] = []
        with open(csv_path, newline="", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                parts = line.split(",")
                tag = parts[0]

                if tag == "info":
                    if len(parts) >= 3:
                        key, val = parts[1], parts[2]
                        if key == "match_id":
                            match_id = val
                        elif key == "date":
                            date = val
                        elif key == "team" and val not in teams:
                            teams.append(val)
                    continue

                if tag != "ball" or len(parts) < 9:
                    continue

                # Determine bowling team (the team not batting)
                batting_team = parts[3] if len(parts) > 3 else ""
                bowling_team = ""
                if len(teams) == 2:
                    bowling_team = teams[1] if batting_team == teams[0] else teams[0]

                over_ball = parts[2]
                try:
                    over_str, ball_str = over_ball.split(".")
                    over_val = float(over_str)
                    ball_val = float(ball_str)
                except (ValueError, AttributeError):
                    over_val = 0.0
                    ball_val = 0.0

                runs_batter = self._safe_int(parts[7]) if len(parts) > 7 else 0
                runs_extra = self._safe_int(parts[8]) if len(parts) > 8 else 0
                wicket_type = parts[14].strip('"') if len(parts) > 14 else ""
                is_wicket = 1 if wicket_type else 0

                records.append({
                    "match_id": match_id or os.path.basename(csv_path).replace(".csv", ""),
                    "date": date or "",
                    "innings": parts[1] if len(parts) > 1 else "1",
                    "over": over_val,
                    "ball": ball_val,
                    "batter": parts[4] if len(parts) > 4 else "",
                    "non_striker": parts[5] if len(parts) > 5 else "",
                    "bowler": parts[6] if len(parts) > 6 else "",
                    "fielder": parts[15].strip('"') if len(parts) > 15 else "",
                    "runs_batter": runs_batter,
                    "runs_extra": runs_extra,
                    "runs_total": runs_batter + runs_extra,
                    "is_wicket": is_wicket,
                    "wicket_type": wicket_type,
                    "batting_team": batting_team,
                    "bowling_team": bowling_team,
                })
        return records

    @staticmethod
    def _safe_int(val: str) -> int:
        try:
            return int(float(val))
        except (TypeError, ValueError):
            return 0

    @staticmethod
    def _safe_float(val: str) -> float:
        try:
            return float(val)
        except (TypeError, ValueError):
            return 0.0

    def load_bbl_data(
        self,
        max_matches: Optional[int] = None,
        use_synthetic_fallback: bool = False,
    ) -> pd.DataFrame:
        if use_synthetic_fallback:
            raise ValueError("Synthetic fallback has been removed; supply real archive data")
        zip_path = self.fetch_zip()
        if zip_path:
            df = self.extract_and_parse(zip_path, max_matches=max_matches)
            if not df.empty:
                # compute runs_total
                df["runs_total"] = df["runs_batter"] + df["runs_extra"]
                return df

        return pd.DataFrame()


def load_bbl_data(
    max_matches: Optional[int] = None,
    cache_dir: Optional[str | Path] = None,
    use_synthetic_fallback: bool = False,
) -> pd.DataFrame:
    loader = CricsheetLoader(cache_dir=cache_dir)
    return loader.load_bbl_data(
        max_matches=max_matches, use_synthetic_fallback=use_synthetic_fallback
    )
