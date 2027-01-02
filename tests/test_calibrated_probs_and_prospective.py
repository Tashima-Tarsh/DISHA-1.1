"""Tests for base-rate calibrated rank probabilities and honest prospective auditing."""
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.cvc_portfolio_guard import (
    build_prelock_probability_record,
    calibrated_rank_probabilities,
)
from scripts.evaluate_prospective_calibration import evaluate_pairs


def test_calibrated_rank_probabilities_eliminate_390x_inflation():
    # THU vs SCO 2027-01-02 Rs49 (216,471 spots) & Rs19 (56,149 spots)
    r49 = calibrated_rank_probabilities(0.0416, 0.0338, 0.572, 1, 216_471)
    p = r49["probabilities"]
    assert 0.0 < p["rank1"] <= p["top5"] <= p["top10"] <= p["top100"] <= p["top1pct"] < 1.0
    # Must be near true base rate (~4.6e-5), NOT the old 0.018035 (390x inflated!) bug.
    assert p["top10"] < 0.001
    assert p["top100"] < 0.01
    assert r49["prospective_rank_probability_calibrated"] is False
    assert r49["source_clean_rows"] == 4_957_202

    r19 = calibrated_rank_probabilities(0.0416, 0.0907, 0.503, 1, 56_149)
    # Must NOT return old 0.160005 (90x inflated!) bug.
    assert r19["probabilities"]["top100"] < 0.02
    assert r19["probabilities"]["top10"] < 0.005


def test_build_prelock_probability_record_has_valid_sha256_and_fields():
    xi = [f"P{i}" for i in range(11)]
    rec = build_prelock_probability_record(
        match_id="2027-01-02-thu-vs-sco",
        match_date="2027-01-02",
        contest_spots=216_471,
        captain="P0",
        vc="P1",
        players=xi,
        c_prob=0.0416,
        vc_prob=0.0338,
        avg_sel=0.572,
        sub20_count=1,
        sub10_count=0,
        chalk70_count=3,
        captured_at_utc="2027-01-02T07:50:00+00:00",
        lock_at_utc="2027-01-02T08:15:00+00:00",
        entry_fee_inr=49.0,
    )
    for k in ("rank1_prob", "top5_prob", "top10_prob", "top100_prob", "forecast_sha256"):
        assert rec[k] is not None
    assert rec["rank1_prob"] <= rec["top5_prob"] <= rec["top10_prob"] <= rec["top100_prob"]
    body = {k: v for k, v in rec.items() if k != "forecast_sha256"}
    expected_sha = hashlib.sha256(
        json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    assert rec["forecast_sha256"] == expected_sha


def test_evaluate_pairs_blocks_missing_or_inflated_and_passes_calibrated():
    xi = [f"P{i}" for i in range(11)]
    # 1) Inflated 0.16 top100 probabilities MUST FAIL!
    inflated = []
    for i in range(10):
        rec = build_prelock_probability_record(
            match_id=f"m_inf_{i}",
            match_date="2027-01-02",
            contest_spots=56_149,
            captain="P0",
            vc="P1",
            players=xi,
            c_prob=0.04,
            vc_prob=0.03,
            avg_sel=0.50,
            sub20_count=1,
            captured_at_utc="2027-01-02T07:50:00+00:00",
            lock_at_utc="2027-01-02T08:15:00+00:00",
        )
        rec["top100_prob"] = 0.160005  # old broken value!
        rec["forecast_sha256"] = hashlib.sha256(
            json.dumps({k: v for k, v in rec.items() if k != "forecast_sha256"}, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        inflated.append({"prelock": rec, "actual_rank": 4680})
    bad = evaluate_pairs(inflated, min_fixtures=10)
    assert bad["prospective_rank_probability_calibrated"] is False
    assert bad["metrics_by_tier"]["top100"]["passed"] is False

    # 2) Missing probabilities MUST be rejected (models old Dec 27-Jan 01 files)!
    missing = [{"prelock": {"match_id": "old", "contest_spots": 200_000}, "actual_rank": 5406}]
    miss_res = evaluate_pairs(missing, min_fixtures=1)
    assert miss_res["valid_distinct_fixtures"] == 0
    assert miss_res["prospective_rank_probability_calibrated"] is False

    # 3) Properly calibrated base-rate probabilities (slightly below uniform when no rank1 hit) PASS!
    good = []
    for i in range(10):
        spots = 200_000
        body = {
            "schema": "disha.prelock-probability-record.v1",
            "match_id": f"m_ok_{i}",
            "captured_at_utc": "2027-01-02T07:50:00+00:00",
            "lock_at_utc": "2027-01-02T08:15:00+00:00",
            "contest_spots": spots,
            "rank1_prob": 0.9 / spots,
            "top5_prob": 4.5 / spots,
            "top10_prob": 9.0 / spots,
            "top100_prob": 90.0 / spots,
        }
        body["forecast_sha256"] = hashlib.sha256(
            json.dumps(body, sort_keys=True, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        good.append({"prelock": body, "actual_rank": 15000})
    ok_res = evaluate_pairs(good, min_fixtures=10)
    assert ok_res["valid_distinct_fixtures"] == 10
    assert ok_res["prospective_rank_probability_calibrated"] is True
