"""Centralized DuckDB archive path resolution for gl_engine."""
from __future__ import annotations

import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"


def resolve_t20_db_path() -> Path:
    """Return the path to the historical T20 DuckDB database."""
    env_override = os.getenv("CRICKET_T20_DB")
    if env_override:
        return Path(env_override)
    canonical = DATA_DIR / "t20.duckdb"
    if canonical.exists():
        return canonical
    legacy_root = PROJECT_ROOT / "t20.duckdb"
    if legacy_root.exists():
        return legacy_root
    return canonical


def resolve_wt20_db_path() -> Path:
    """Return the path to the historical WT20 DuckDB database."""
    env_override = os.getenv("CRICKET_WBBL_DB")
    if env_override:
        return Path(env_override)
    return DATA_DIR / "cricsheet_wt20.duckdb"
