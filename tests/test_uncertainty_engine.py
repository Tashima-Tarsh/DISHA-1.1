"""Tests for market-unpriced uncertainty & surprise engine."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from gl_engine.intelligence.uncertainty_engine import (
    compute_uncertainty_profiles,
    low_history_tail_multiplier,
    select_surprise_slots,
    simulate_four_script_mixture,
)


def test_low_history_fat_tail_preserves_mean_and_widens_p99():
    rng = np.random.default_rng(7)
    base = np.column_stack([
        rng.normal(40.0, 20.0, size=400),  # veteran (20 matches)
        rng.normal(40.0, 20.0, size=400),  # rookie (2 matches)
    ])
    profs = compute_uncertainty_profiles(
        base,
        names=["Veteran", "Rookie"],
        roles=["BAT", "BAT"],
        sel_pcts=[60.0, 10.0],
        historical_matches=[20, 2],
        batting_slots=[5, 2],
    )
    by_name = {p["name"]: p for p in profs}
    assert low_history_tail_multiplier(2) == 1.45
    assert low_history_tail_multiplier(20) == 1.0
    # Mean unchanged!
    assert abs(by_name["Rookie"]["mean"] - by_name["Veteran"]["mean"]) < 5.0
    # Rookie upper tail widened + promoted top-order boost!
    assert by_name["Rookie"]["p99_adj"] > by_name["Veteran"]["p99_adj"]
    assert by_name["Rookie"]["promoted_role"] is True
    assert by_name["Rookie"]["surprise_score"] > by_name["Veteran"]["surprise_score"]


def test_hea_vs_hur_weibgen_and_vidler_surface_as_top_surprises():
    rng = np.random.default_rng(42)
    names = ["M Labuschagne", "SH Johnson", "TK Curran", "HD Weibgen", "CA Vidler", "TB Robinson"]
    roles = ["AR", "BOWL", "BOWL", "BAT", "BOWL", "BAT"]
    sel = [80.0, 65.0, 55.0, 12.0, 22.0, 18.0]
    hist = [40, 25, 35, 3, 4, 5]
    slots = [4, 10, 8, 2, 11, 3]
    base = np.column_stack([
        np.clip(rng.normal(55, 28, 500), 0, 180),
        np.clip(rng.normal(52, 26, 500), 0, 160),
        np.clip(rng.normal(60, 28, 500), 0, 175),
        np.clip(rng.normal(35, 25, 500), 0, 150),  # HD Weibgen
        np.clip(rng.normal(48, 30, 500), 0, 160),  # CA Vidler
        np.clip(rng.normal(36, 24, 500), 0, 140),  # TB Robinson
    ])
    profs = compute_uncertainty_profiles(
        base, names=names, roles=roles, sel_pcts=sel,
        historical_matches=hist, batting_slots=slots,
    )
    picks = select_surprise_slots(profs, top_k=2, max_sel_pct=35.0, min_p95_adj=70.0)
    pick_names = {p["name"] for p in picks}
    assert "HD Weibgen" in pick_names
    assert "CA Vidler" in pick_names or "TB Robinson" in pick_names


def test_four_script_mixture_deterministic_and_finite():
    rng = np.random.default_rng(1)
    base = np.clip(rng.normal(45, 20, size=(500, 6)), 0, 150)
    roles = ["WK", "BAT", "BAT", "AR", "BOWL", "BOWL"]
    slots = [3, 1, 2, 5, 9, 10]
    hist = [20, 3, 25, 15, 2, 30]
    r1 = simulate_four_script_mixture(base, roles=roles, batting_slots=slots, historical_matches=hist, seed=99)
    r2 = simulate_four_script_mixture(base, roles=roles, batting_slots=slots, historical_matches=hist, seed=99)
    assert np.array_equal(r1["samples"], r2["samples"])
    assert np.isfinite(r1["samples"]).all()
    assert sum(r1["script_counts"].values()) == 500
    assert all(v > 40 for v in r1["script_counts"].values())
