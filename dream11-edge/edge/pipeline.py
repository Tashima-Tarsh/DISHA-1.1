"""Full orchestration. CLI and dashboard both call this."""
from __future__ import annotations
from datetime import datetime
from pathlib import Path
from typing import Optional
from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from .config import settings
from .features import build as build_features
from .model import projection_model as PM
from .model import projections as PR
from .optimize import field as F
from .optimize import portfolio as PF
from .optimize.constraints import Ctx


_DELIVERY_CACHE: Optional[pd.DataFrame] = None


def load_historical_balls(ref_date=None) -> Optional[pd.DataFrame]:
    """Queries real historical ball-by-ball deliveries up to ref_date without lookahead leakage."""
    global _DELIVERY_CACHE
    db_path = settings().data_dir / "cricsheet_wt20.duckdb"
    if not db_path.exists():
        alt = Path(__file__).resolve().parent.parent.parent / "data" / "cricsheet_wt20.duckdb"
        if alt.exists():
            db_path = alt

    if not db_path.exists():
        return None

    try:
        import duckdb
        con = duckdb.connect(str(db_path), read_only=True)
        query = """
            SELECT 
                match_id, match_date, over, ball,
                batter AS batter_id, bowler AS bowler_id,
                runs_batter AS runs,
                CASE WHEN is_wicket = 1 THEN 'W' ELSE CAST(runs_batter AS VARCHAR) END AS outcome,
                CASE WHEN over < 6 THEN 'pp' WHEN over < 16 THEN 'mid' ELSE 'death' END AS phase,
                '' AS bowl_style
            FROM deliveries
        """
        if ref_date is not None:
            date_str = ref_date.strftime("%Y-%m-%d")
            query += f" WHERE match_date < '{date_str}'"
        return con.execute(query).df()
    except Exception:
        return None


def build_match(roster: pd.DataFrame, match: dict, *, n_sims=None, n_field=None,
                n_entries=None, risk=0.0, locked=(), banned=(), seed=11,
                progress=None):
    st = settings()
    n_sims = n_sims or st.sim.n_sims
    n_field = n_field or st.sim.n_field
    n_entries = n_entries or st.sim.n_entries

    ref = datetime.now(ZoneInfo(st.tz))
    balls = load_historical_balls(ref)
    feats = build_features(match, roster, balls, ref)
    proj = PM.project_frame(feats)
    roster = roster.drop(columns=["proj", "sd", "p_dnb"], errors="ignore").merge(
        proj, on="player_id", how="left")

    if progress:
        progress("simulating")
    marginals = PR.fit_marginals(roster, roster.proj, roster.sd, roster.p_dnb)
    sims, ids, corr, err = PR.run(roster, marginals, match.get("pitch_class", "flat"),
                                  n_sims, seed=seed)

    own = dict(zip(roster.player_id, roster.own_pct))
    summary = PR.summarise(sims, ids, own)
    roster = roster.drop(columns=["proj", "sd", "boom", "own_pct", "leverage"], errors="ignore").merge(
        summary[["player_id", "proj", "sd", "boom", "own_pct", "leverage"]],
        on="player_id", how="left")

    ctx = Ctx.from_frame(roster)
    idx = {p: i for i, p in enumerate(ids)}
    rng = np.random.default_rng(seed)

    if progress:
        progress("building field")
    field = F.build_field(ctx, n_field, rng)
    fsc = F.field_scores(field, sims, idx)

    if progress:
        progress("optimising portfolio")
    port = PF.build(ctx, sims, idx, fsc, n_entries, rng, risk=risk,
                    locked=locked, banned=banned)

    expo = dict(PF.exposure_report(port, ctx))
    roster["expo"] = roster.player_id.map(expo).fillna(0.0)
    return dict(roster=roster, portfolio=port, corr=corr, err=err,
                field_n=len(field), sims=n_sims, ids=ids)
