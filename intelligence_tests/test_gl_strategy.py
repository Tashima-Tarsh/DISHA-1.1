import numpy as np
import pytest

from gl_engine.intelligence.gl_strategy import (
    HERO11_RANK1_RULES,
    blend_domestic_prior,
    build_scenario_portfolio,
    chase_specialist_profile,
    differential_triggers,
    estimate_prelock_ownership,
    player_volatility_metrics,
    run_full_gl_strategy,
    score_correlated_cvc_pairs,
    select_backups,
)


def _sample_pool():
    # Realistic 22-player pool supporting 1-1-7-2, 1-2-5-3, 1-2-3-5, etc.
    roles = ["WK", "BAT", "BAT", "AR", "AR", "AR", "AR", "BOWL", "BOWL", "BOWL", "BOWL"]
    credits = [8.0, 9.0, 8.5, 9.0, 8.5, 8.0, 7.5, 8.5, 8.0, 7.5, 7.0]
    pool = []
    for side_idx, team in enumerate(("A", "B")):
        for i in range(11):
            idx = side_idx * 11 + i
            pool.append({
                "id": f"p{idx}",
                "name": f"Player {idx}",
                "team": team,
                "role": roles[i],
                "credits": credits[i],
                "ownership": 80.0 if i in (0, 3) else (12.0 if i in (6, 10) else 45.0),
                "captain_ownership": 25.0 if i == 3 else 3.0,
                "batting_position": 1 if i == 1 else (3 if i == 3 else 7),
                "baseline_batting_position": 5 if i == 1 else 3,
                "new_death_role": i == 10,
                "returning_from_injury": i == 6,
                "confirmed_xi": True,
                "is_weaker_team": team == "B",
                "expected_overs": 4.0 if roles[i] == "BOWL" else 2.0,
                "negative_matchup": i == 0,
                "domestic_stats": {"fantasy_avg": 62.0, "matches": 12} if i == 10 else None,
                "match_history": [
                    {"innings": 1, "runs": 15, "balls": 14, "not_out": False},
                    {"innings": 2, "runs": 45, "balls": 30, "not_out": True},
                    {"innings": 2, "runs": 38, "balls": 24, "not_out": False},
                    {"innings": 2, "runs": 52, "balls": 32, "not_out": False},
                ] if i == 1 else [],
            })
    return pool


def _sample_matrix(seed=123, n_sims=60):
    rng = np.random.default_rng(seed)
    base = np.linspace(25.0, 65.0, 22)
    return np.maximum(0.0, rng.normal(loc=base, scale=18.0, size=(n_sims, 22)))


def test_volatility_metrics_cv_and_inter_sd():
    pool = _sample_pool()
    ids = [p["id"] for p in pool]
    samples = _sample_matrix()
    ensemble = {
        "graph": {pid: 50.0 for pid in ids},
        "transformer": {pid: 60.0 for pid in ids},
        "xgboost": {pid: 55.0 for pid in ids},
    }
    vol = player_volatility_metrics(samples, ids, ensemble_projections=ensemble)
    assert len(vol) == 22
    assert vol["p0"]["cv"] > 0
    assert vol["p0"]["inter_sd"] == pytest.approx(5.0)


def test_differential_triggers_detect_boost_and_fade():
    pool = _sample_pool()
    t_promo = differential_triggers(pool[1])
    assert "batting_order_promotion" in t_promo["boost_flags"]
    t_death = differential_triggers(pool[10], volatility={"cv": 0.9})
    assert "new_bowling_role" in t_death["boost_flags"]
    assert "high_cv_upside_punt" in t_death["boost_flags"]
    assert t_death["is_low_owned_differential"] is True
    t_fade = differential_triggers(pool[0])
    assert "recency_bias_fade" in t_fade["fade_flags"]


def test_correlated_cvc_pairs_and_archetypes():
    pool = _sample_pool()
    ids = [p["id"] for p in pool]
    samples = _sample_matrix()
    lineup = ids[:11]
    pairs = score_correlated_cvc_pairs(samples, ids, pool, lineup, top_k=5)
    assert len(pairs) == 5
    assert pairs[0]["leverage_score"] >= pairs[-1]["leverage_score"]
    assert pairs[0]["calibrated"] is False


def test_hero11_rank1_rules_allow_7_ar_formation():
    from gl_engine.intelligence.hidden_gems import _valid_portfolio_xi

    rows = (
        [{"side": "A", "role": "WK", "credits": 8.0}]
        + [{"side": "A", "role": "BAT", "credits": 8.5}]
        + [{"side": "A", "role": "AR", "credits": 8.5}] * 5
        + [{"side": "B", "role": "AR", "credits": 8.0}] * 2
        + [{"side": "B", "role": "BOWL", "credits": 7.5}] * 2
    )
    assert _valid_portfolio_xi(list(range(11)), rows, HERO11_RANK1_RULES) is True


def test_scenario_portfolio_ownership_backups_domestic_chase_and_full_run():
    pool = _sample_pool()
    ids = [p["id"] for p in pool]
    samples = _sample_matrix()

    est = estimate_prelock_ownership(pool)
    assert len(est) == 22
    assert all(row["ownership_calibrated"] is False for row in est)

    blend = blend_domestic_prior(30.0, {"fantasy_avg": 60.0, "matches": 10}, domestic_weight=0.5)
    assert blend["prior_type"] == "DOMESTIC_BLEND"
    assert blend["blended_mean"] == pytest.approx(45.0)

    chase = chase_specialist_profile(pool[1]["match_history"])
    assert chase["tag"] == "CHASE_SPECIALIST"

    port = build_scenario_portfolio(samples, ids, pool, scenario_quotas={"BALANCED": 1, "HIGH_SCORING": 1})
    assert port["team_count"] == 2
    assert port["rank_probability_calibrated"] is False

    backups = select_backups(port["teams"][0]["players"], pool, samples, ids, count=4)
    assert [b["slot"] for b in backups] == ["B1", "B2", "B3", "B4"]

    full = run_full_gl_strategy(samples, ids, pool, scenario_quotas={"BALANCED": 1, "LOW_SCORING_GRIND": 1})
    assert full["rank_probability_calibrated"] is False
    assert full["ownership_calibrated"] is False
    assert len(full["portfolio"]["teams"]) >= 1
    assert "p1" in full["chase_profiles"]
    assert "p10" in full["domestic_blends"]
