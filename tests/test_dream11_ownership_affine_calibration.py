import copy
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

from scripts.evaluate_dream11_bbl_affine_calibration import run


def _fixture():
    report = {"schema_version": "disha.bbl.full-match-validation.v1",
              "trajectories_per_match": 5, "analyses": []}
    exposure = {"matches": []}
    for i in range(30):
        ids = [f"p{j}" for j in range(22)]
        mean = np.arange(22, dtype=float) + i + 25
        samples = (mean + np.arange(-2, 3)[:, None]).tolist()
        y = .5 * mean + 10
        report["analyses"].append({"match_id": str(i), "player_ids": ids,
                                  "samples": samples, "actual_fantasy": dict(zip(ids, y.tolist()))})
        exposure["matches"].append({"match_id": str(i), "dates": [(date(2024, 1, 1) + timedelta(days=i)).isoformat()]})
    return report, exposure


def test_fixed_affine_candidate_and_no_target_test_leakage():
    report, exposure = _fixture()
    out = run(report, exposure)
    assert np.isclose(out["fit"]["slope"], .5)
    assert np.isclose(out["fit"]["intercept"], 10)
    assert out["candidate"]["mae"] < out["baseline"]["mae"]
    assert out["independent_qualification"] is False
    assert out["production_promotion"] is False
    modified = copy.deepcopy(report)
    for row in modified["analyses"][18:]:
        row["actual_fantasy"] = {p: x + 100 for p, x in row["actual_fantasy"].items()}
    assert run(modified, exposure)["fit"] == out["fit"]


def test_same_day_fixtures_do_not_cross_split_boundaries():
    report, exposure = _fixture()
    exposure["matches"][11]["dates"] = exposure["matches"][12]["dates"]
    out = run(report, exposure)
    dates = [{r["date"] for r in v} for v in out["splits"].values()]
    assert all(not a.intersection(b) for i, a in enumerate(dates) for b in dates[i + 1:])


def test_ownership_partial_preserves_denominator_and_aggregate_only():
    source = Path(__file__).resolve().parents[1] / "data/research/dream11/ipl_pbks_rr_public_ownership_partial.json"
    doc = json.loads(source.read_text())
    v = doc["validation"]
    n = v["parsed_valid_entries"]
    assert n == 338
    assert v["quarantined_entries"] == 1
    assert n + v["quarantined_entries"] == doc["source"]["declared_entries"]
    assert sum(x["selected_count"] for x in doc["players"]) == n * 11
    assert sum(x["captain_count"] for x in doc["players"]) == n
    assert sum(x["vice_captain_count"] for x in doc["players"]) == n
    assert all(np.isclose(x["selection_share"], x["selected_count"] / n) for x in doc["players"])
    assert v["participant_identifiers_retained"] is False
    assert doc["qualified"] is False
