"""Cross-check immutable packaged Hero11 evidence, without conflating research scopes."""
from functools import lru_cache
from pathlib import Path
import hashlib
import json

DATA = Path(__file__).resolve().parent.parent / "data"


@lru_cache(maxsize=1)
def hero11_evidence():
    names = ("duplication_model_v3", "rank1_ev_calibrator_v4", "hero11_full_opponent_rank")
    artifacts, digests = {}, {}
    for name in names:
        raw = (DATA / (name + ".json")).read_bytes()
        artifacts[name] = json.loads(raw)
        digests[name] = hashlib.sha256(raw).hexdigest()
    duplication, rank, full = (artifacts[name] for name in names)
    contests = full["contests"]
    fixtures = full["fixtures"]
    fit_rows = duplication["total_real_teams"]
    full_rows = full["clean_rows"]
    members = full["reported_members"]
    if not (0 < fixtures <= contests == duplication["trained_on_clean_matches"]
            == rank["trained_on_clean_matches"]
            and 0 < fit_rows == rank["total_real_teams_universe"] <= full_rows <= members
            == duplication["total_members_reported"]):
        raise ValueError("Hero11 model and historical field evidence population mismatch")
    return {
        "schema": "disha.hero11-scientific-evidence.v1",
        "through": full["through"],
        "contests": contests,
        "distinct_fixtures": fixtures,
        "duplication_and_rank_fit_rows": fit_rows,
        "full_historical_rank_rows": full_rows,
        "reported_members": members,
        "fit_row_coverage": fit_rows / members,
        "historical_rank_row_coverage": full_rows / members,
        "artifact_sha256": digests,
        "scope": "RETROSPECTIVE_HELDOUT_FIXTURE_EVIDENCE",
        "prospective_rank_probability_calibrated": False,
    }
