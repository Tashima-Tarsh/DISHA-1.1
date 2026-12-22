"""Fixes: held-out P90 calibration harness + entry sizing (books gaps)."""
import pytest

from gl_engine.intelligence.entry_sizing import kelly_fraction, recommend_entries
from gl_engine.intelligence.p90_calibration import actual_match_stats, calibration_report


def test_calibration_report_coverage():
    pred = {f"p{i}": {0.5: 50.0, 0.8: 70.0, 0.9: 80.0, 0.95: 90.0} for i in range(10)}
    act = {f"p{i}": 60.0 for i in range(10)}  # between q50 and q80 for all
    r = calibration_report(pred, act)
    assert r["n"] == 10 and r["cov@90"] == 1.0 and r["cov@50"] == 0.0
    assert r["status"] == "MISCALIBRATED"
    perfect = {f"p{i}": 100.0 for i in range(10)}
    r2 = calibration_report(pred, perfect)
    assert r2["cov@95"] == 0.0


def test_actual_stats_from_doc():
    doc = {"innings": [{"overs": [{"over": 0, "deliveries": [
        {"batter": "A", "bowler": "B", "runs": {"batter": 4, "total": 4}, "wickets": []},
        {"batter": "A", "bowler": "B", "runs": {"batter": 0, "total": 0},
         "wickets": [{"player_out": "A", "kind": "bowled"}]},
    ]}]}]}
    s = actual_match_stats(doc)
    assert s["A"]["runs"] == 4 and s["A"]["out"] is True and s["B"]["wickets"] == 1


def test_entry_sizing_no_edge_is_minimal_and_edge_scales():
    no_edge = recommend_entries(100000, 100, field_size=100000)
    assert no_edge["probability_source"] == "FIELD_IMPLIED_NO_EDGE"
    assert no_edge["entries_recommended"] == 0  # Kelly=0 at fair odds
    edge = recommend_entries(100000, 10, field_size=100000, modelled_top1_prob=0.001)
    assert edge["entries_recommended"] > 0
    assert edge["stake_fraction_of_bankroll"] <= 0.05 + 1e-9 and edge["stake"] == edge["entries_recommended"] * 10
    assert edge["expected_entries_to_first_top1"] == 1000.0
    with pytest.raises(ValueError):
        recommend_entries(0, 100)
    assert kelly_fraction(0.5, 2.0) == pytest.approx(0.0)


def test_heldout_calibration_runs_on_real_archive_subset():
    from gl_engine.intelligence.p90_calibration import run_heldout_calibration
    from gl_engine.intelligence.venue_conditions import load_documents
    docs = list(load_documents("data/cricsheet/ipl_json.zip"))
    r = run_heldout_calibration(docs, n_matches=2, n_sims=20, seed=7)
    assert r["n"] >= 20 and "cov@90" in r
    assert r["heldout_matches"] == 2
