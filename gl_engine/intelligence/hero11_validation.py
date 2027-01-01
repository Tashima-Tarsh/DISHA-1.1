"""Optional Polars + Pandera validation and fast leaderboard analytics for Hero11 data.

Install optional extra before use:
    pip install -e ".[analytics]"
"""
from __future__ import annotations

from collections.abc import Sequence
from typing import Any


def _require_analytics() -> tuple[Any, Any, Any]:
    try:
        import pandera.pandas as pa
    except ImportError:
        try:
            import pandera as pa  # type: ignore[no-redef]
        except ImportError as exc:
            raise ImportError(
                "Missing optional dependency 'pandera'. Install with: pip install -e '.[analytics]'"
            ) from exc
    try:
        import pandas as pd
        import polars as pl
    except ImportError as exc:
        raise ImportError(
            "Missing optional dependency 'polars' or 'pandas'. Install with: pip install -e '.[analytics]'"
        ) from exc
    return pa, pd, pl


def validate_hero11_player_table(
    rows: Sequence[dict[str, Any]],
    *,
    check_totals: bool = True,
) -> dict[str, Any]:
    """Validate scraped Hero11 player rows with Pandera.

    Enforces bounds (Sel%/C%/VC% in [0, 100], credits in [4.0, 15.0], valid role),
    uniqueness of (team, name), and optional near-complete field totals.
    """
    pa, pd, _ = _require_analytics()
    if not rows:
        raise ValueError("Hero11 player table cannot be empty")
    df = pd.DataFrame(list(rows))
    schema = pa.DataFrameSchema(
        {
            "team": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=2, max_value=12)),
            "name": pa.Column(str, nullable=False, checks=pa.Check.str_length(min_value=2, max_value=60)),
            "role": pa.Column(str, nullable=False, checks=pa.Check.isin(["WK", "BAT", "AR", "BOWL"])),
            "credits": pa.Column(float, nullable=False, checks=pa.Check.in_range(4.0, 15.0), coerce=True),
            "sel_pct": pa.Column(float, nullable=False, checks=pa.Check.in_range(0.0, 100.0), coerce=True),
            "c_pct": pa.Column(float, nullable=True, checks=pa.Check.in_range(0.0, 100.0), coerce=True),
            "vc_pct": pa.Column(float, nullable=True, checks=pa.Check.in_range(0.0, 100.0), coerce=True),
        },
        unique=["team", "name"],
        strict=False,
    )
    validated = schema.validate(df, lazy=True)
    sel_sum = float(validated["sel_pct"].sum())
    c_sum = float(validated["c_pct"].fillna(0.0).sum())
    vc_sum = float(validated["vc_pct"].fillna(0.0).sum())
    if check_totals:
        if not (950.0 <= sel_sum <= 1150.0):
            raise ValueError(f"Hero11 Sel% sum out of range [950, 1150]: {sel_sum:.2f}%")
        if not (90.0 <= c_sum <= 105.0):
            raise ValueError(f"Hero11 C% sum out of range [90, 105]: {c_sum:.2f}%")
        if not (90.0 <= vc_sum <= 105.0):
            raise ValueError(f"Hero11 VC% sum out of range [90, 105]: {vc_sum:.2f}%")
    return {
        "rows": int(len(validated)),
        "sel_pct_sum": round(sel_sum, 2),
        "c_pct_sum": round(c_sum, 2),
        "vc_pct_sum": round(vc_sum, 2),
        "valid": True,
    }


def summarize_hero11_leaderboard_polars(
    rows: Sequence[dict[str, Any]],
    *,
    top_n_cvc: int = 15,
) -> dict[str, Any]:
    """Summarize Hero11 contest lineups rapidly with Polars.

    Each row must contain `captain`, `vice_captain`, and `xi` (sequence of 11 player names).
    """
    _, _, pl = _require_analytics()
    if not rows:
        raise ValueError("Leaderboard rows cannot be empty")
    normalized = []
    for r in rows:
        xi = list(r["xi"])
        if len(xi) != 11:
            raise ValueError(f"Each lineup must have 11 players, got {len(xi)}")
        c, vc = str(r["captain"]), str(r["vice_captain"])
        if c == vc:
            raise ValueError(f"Captain and vice-captain must differ: {c}")
        normalized.append(
            {
                "captain": c,
                "vice_captain": vc,
                "xi": xi,
                "lineup_key": f"{c}|{vc}|" + "|".join(sorted(xi)),
            }
        )
    df = pl.DataFrame(normalized)
    n_total = df.height
    n_unique = df.select(pl.col("lineup_key").n_unique()).item()

    sel_df = (
        df.select(pl.col("xi"))
        .explode("xi")
        .group_by("xi")
        .len()
        .rename({"xi": "player", "len": "sel_count"})
    )
    cap_df = df.group_by("captain").len().rename({"captain": "player", "len": "c_count"})
    vc_df = df.group_by("vice_captain").len().rename({"vice_captain": "player", "len": "vc_count"})
    players_df = (
        sel_df.join(cap_df, on="player", how="left")
        .join(vc_df, on="player", how="left")
        .with_columns(
            pl.col("c_count").fill_null(0),
            pl.col("vc_count").fill_null(0),
        )
        .with_columns(
            (pl.col("sel_count") * 100.0 / n_total).round(3).alias("sel_pct"),
            (pl.col("c_count") * 100.0 / n_total).round(3).alias("c_pct"),
            (pl.col("vc_count") * 100.0 / n_total).round(3).alias("vc_pct"),
        )
        .sort("sel_count", descending=True)
    )
    cvc_df = (
        df.group_by(["captain", "vice_captain"])
        .len()
        .rename({"len": "count"})
        .with_columns((pl.col("count") * 100.0 / n_total).round(4).alias("pct"))
        .sort("count", descending=True)
        .head(top_n_cvc)
    )
    return {
        "total_teams": n_total,
        "unique_lineups": int(n_unique),
        "duplication_rate_pct": round(100.0 * (1.0 - n_unique / n_total), 2),
        "players": players_df.select(["player", "sel_pct", "c_pct", "vc_pct"]).to_dicts(),
        "top_cvc_pairs": cvc_df.to_dicts(),
    }
