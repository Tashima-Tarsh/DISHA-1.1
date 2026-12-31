"""Open data hub: Cricsheet, public references and recorded public evidence."""
from typing import Dict, Any, Optional
from ..cricsheet import CricsheetDatabase

PROVIDER_METADATA = {
    "cricsheet": {"name": "Cricsheet", "documentation": "https://cricsheet.org/downloads/",
                  "best_use": "Open historical ball-by-ball archive", "cost": "Free"},
    "cricdata": {"name": "Public cricket references", "documentation": "https://github.com/arnavbonigala/cricdata",
                 "best_use": "Reference discovery only; never confirms XI", "cost": "Free"}
}


class UnifiedCricketDataHub:
    def __init__(self, cricsheet_data_dir: Optional[str] = None, **retired_options):
        self.cricsheet = CricsheetDatabase(cricsheet_data_dir)

    def get_providers_status(self) -> Dict[str, Any]:
        """Configuration plus measured local readiness; external services are not probed here."""
        import duckdb
        import time
        import importlib.util
        from ..db_paths import resolve_t20_db_path
        path = resolve_t20_db_path()
        local = {"active": False, "status": "UNAVAILABLE", "mode": "UNAVAILABLE",
                 "authenticated": None, "reachable": False, "freshly_synchronised": None,
                 "latency_ms": None, "records_indexed": None, "matches_cached": None,
                 "last_sync": None, "info": PROVIDER_METADATA["cricsheet"]}
        if path.exists():
            started = time.perf_counter()
            try:
                with duckdb.connect(str(path), read_only=True) as con:
                    matches = con.execute("SELECT count(*) FROM matches").fetchone()[0]
                    deliveries = con.execute("SELECT count(*) FROM deliveries").fetchone()[0]
                local.update(active=True, status="LOCAL_ARCHIVE_READY", mode="DUCKDB_COLUMNAR",
                             reachable=True, matches_cached=matches, records_indexed=deliveries,
                             latency_ms=round((time.perf_counter()-started)*1000, 2))
            except Exception as exc:
                local.update(status="ERROR", error_type=type(exc).__name__)
        result = {"cricsheet": local}
        result["cricdata"] = {"active": False, "configured": importlib.util.find_spec("cricdata") is not None,
                              "status": "NOT_PROBED", "mode": "NOT_PROBED", "authenticated": None,
                              "reachable": None, "freshly_synchronised": None, "latency_ms": None,
                              "records_indexed": None, "last_sync": None, "info": PROVIDER_METADATA["cricdata"]}
        return result

    def fetch_unified_live_match(self, match_id: str, **retired_options) -> Dict[str, Any]:
        from ..free_intake import get_match_state, public_scorecard_state
        state = get_match_state(match_id)
        score = public_scorecard_state(match_id)
        return {**state, "scorecard": score["scorecard"], "scorecard_evidence": score,
                "lineup": state["xi_evidence"], "live_xi_verified": False,
                "live_fantasy_points": None, "commercial_provider_required": False}
