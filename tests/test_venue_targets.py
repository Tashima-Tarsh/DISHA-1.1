"""Tests for venue_targets module - Stage 3/5 vertical component."""
import pytest
import numpy as np
from gl_engine.intelligence.venue_targets import (
    VenueTargets,
    compute_venue_shrinkage,
    fit_venue_hierarchical_model,
)


class TestVenueTargets:
    """Test VenueTargets integration."""

    def test_empty_docs_handle_gracefully(self):
        """Empty doc list should return empty/zero results."""
        docs = []
        venue_targets = VenueTargets(docs)
        
        results = venue_targets.extract_venue_targets()
        assert results == {
            "status": "EMPTY_DOCS",
            "venues": {},
            "aggregates": {},
        }

    def test_single_match_first30_target_extraction(self):
        """Extract first 30 legal ball targets from a match."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Stadium",
                    "overs": 20,
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {
                                "over": 0,
                                "deliveries": [
                                    {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                                    {"batter": "P1", "bowler": "Q1", "runs": {"batter": 0, "extras": 0, "total": 0}, "wickets": [{"kind": "bowled", "player_out": "P1"}]},
                                    {"batter": "P2", "bowler": "Q1", "runs": {"batter": 6, "extras": 0, "total": 6}},
                                ],
                            },
                            {
                                "over": 1,
                                "deliveries": [
                                    {"batter": "P2", "bowler": "Q1", "runs": {"batter": 1, "extras": 1, "total": 2}},
                                ],
                            },
                        ],
                    },
                ],
            }
        ]
        
        venue_targets = VenueTargets(docs)
        results = venue_targets.extract_venue_targets()
        
        assert "venues" in results
        assert "Stadium" in results["venues"]
        venue_result = results["venues"]["Stadium"]
        
        # First 30 balls = 5 overs
        # Match: 3 + 1 = 4 legal balls in overs 0-1
        assert venue_result["first30"]["legal_balls"] == 4
        assert venue_result["first30"]["runs"] == 12  # Total 4+0+6+(1 run+1 extra).
        assert venue_result["first30"]["extras"] == 1
        assert venue_result["first30"]["wickets"] == 1

    def test_first60_score_wickets_extraction(self):
        """Extract first 60 legal ball score and wickets."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Ground",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {"over": i, "deliveries": [
                                {"batter": f"P{i}", "bowler": f"Q{i}", "runs": {"batter": 1, "extras": 0, "total": 1}}
                            ] * 6} for i in range(10)  # 10 completed overs = 60 legal balls
                        ],
                    },
                ],
            }
        ]
        
        venue_targets = VenueTargets(docs)
        results = venue_targets.extract_venue_targets()
        
        assert results["venues"]["Ground"]["first60"]["legal_balls"] == 60
        assert results["venues"]["Ground"]["first60"]["runs"] == 60  # 10 overs * 6 per over
        assert results["venues"]["Ground"]["first60"]["wickets"] == 0

    def test_first_innings_total_extraction(self):
        """Extract first innings total."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Track",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {"over": 0, "deliveries": [
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 0, "extras": 0, "total": 0}},
                            ]},
                            {"over": 1, "deliveries": [
                                {"batter": "P2", "bowler": "Q1", "runs": {"batter": 6, "extras": 0, "total": 6}},
                            ]},
                        ],
                    },
                ],
            }
        ]
        
        venue_targets = VenueTargets(docs)
        results = venue_targets.extract_venue_targets()
        
        assert results["venues"]["Track"]["first_innings"]["total"] == 10
        assert results["venues"]["Track"]["first_innings"]["balls_faced"] == 3

    def test_second_innings_chase_extraction(self):
        """Extract second innings chase targets."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Arena",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {"over": 0, "deliveries": [
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                            ]},
                        ],
                    },
                    {
                        "team": "B",
                        "overs": [
                            {"over": 0, "deliveries": [
                                {"batter": "P2", "bowler": "Q2", "runs": {"batter": 6, "extras": 0, "total": 6}},
                            ]},
                        ],
                    },
                ],
            }
        ]
        
        venue_targets = VenueTargets(docs)
        results = venue_targets.extract_venue_targets()
        
        # First innings: 4 runs
        # Second innings: chasing 5 (4+1), made 6 in 1 ball
        assert results["venues"]["Arena"]["second_innings"]["target"] == 5
        assert results["venues"]["Arena"]["second_innings"]["score"] == 6
        assert results["venues"]["Arena"]["second_innings"]["balls_faced"] == 1
        assert results["venues"]["Arena"]["second_innings"]["wickets"] == 0

    def test_phase_targets_extraction(self):
        """Extract powerplay/middle/death phase targets."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Field",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            # POWERPLAY: overs 0-5
                            {"over": 0, "deliveries": [
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 0, "extras": 0, "total": 0}},
                            ]},
                            {"over": 1, "deliveries": [
                                {"batter": "P2", "bowler": "Q1", "runs": {"batter": 6, "extras": 0, "total": 6}},
                            ]},
                            # MIDDLE: overs 6-15
                            {"over": 6, "deliveries": [
                                {"batter": "P2", "bowler": "Q2", "runs": {"batter": 2, "extras": 0, "total": 2}},
                            ]},
                            # DEATH: overs 16-20
                            {"over": 18, "deliveries": [
                                {"batter": "P3", "bowler": "Q3", "runs": {"batter": 6, "extras": 0, "total": 6}},
                            ]},
                        ],
                    },
                ],
            }
        ]
        
        venue_targets = VenueTargets(docs)
        results = venue_targets.extract_venue_targets()
        
        venue_data = results["venues"]["Field"]
        
        # POWERPLAY: 2 overs, runs=4+0+6=10, boundaries=2 (4 and 6)
        assert venue_data["powerplay"]["legal_balls"] == 3
        assert venue_data["powerplay"]["runs"] == 10
        assert venue_data["powerplay"]["boundaries"] == 2
        
        # MIDDLE: 1 over at 6, runs=2
        assert venue_data["middle"]["legal_balls"] == 1
        assert venue_data["middle"]["runs"] == 2
        
        # DEATH: 1 over at 18, runs=6, boundaries=1
        assert venue_data["death"]["legal_balls"] == 1
        assert venue_data["death"]["runs"] == 6
        assert venue_data["death"]["boundaries"] == 1

    def test_pace_spin_extraction_with_style_mapping(self):
        """Extract pace/spin targets using bowler-style mapping, not delivery bowl_style."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Park",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {"over": 0, "deliveries": [
                                # Q1 is pace (explicit style mapping)
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                            ]},
                            {"over": 1, "deliveries": [
                                # Q2 is spin (explicit style mapping)
                                {"batter": "P2", "bowler": "Q2", "runs": {"batter": 0, "extras": 0, "total": 0}},
                            ]},
                        ],
                    },
                ],
            }
        ]
        
        # Style mapping: Q1=pace, Q2=spin
        style_map = {
            "Q1": "pace",
            "Q2": "spin",
        }
        
        venue_targets = VenueTargets(docs, style_map=style_map)
        results = venue_targets.extract_venue_targets()
        
        venue_data = results["venues"]["Park"]
        
        # Q1 is pace, bowled 1 legal ball, gave 4 runs (4 is a boundary)
        assert venue_data["pace"]["legal_balls"] == 1
        assert venue_data["pace"]["runs"] == 4
        assert venue_data["pace"]["boundaries"] == 1
        
        # Q2 is spin, bowled 1 legal ball, gave 0 runs
        assert venue_data["spin"]["legal_balls"] == 1
        assert venue_data["spin"]["runs"] == 0
        assert venue_data["spin"]["boundaries"] == 0

    def test_reject_missing_style_as_unknown_not_default_pace(self):
        """Bowler with no style mapping should be unknown, not defaulted to pace."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Stadium",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {"over": 0, "deliveries": [
                                # Q_unknown has no style mapping
                                {"batter": "P1", "bowler": "Q_unknown", "runs": {"batter": 4, "extras": 0, "total": 4}},
                            ]},
                        ],
                    },
                ],
            }
        ]
        
        # No style mapping for Q_unknown
        venue_targets = VenueTargets(docs, style_map={})
        results = venue_targets.extract_venue_targets()
        
        venue_data = results["venues"]["Stadium"]
        
        # Q_unknown has no style, so it should not be counted as pace or spin
        assert venue_data["pace"]["legal_balls"] == 0
        assert venue_data["spin"]["legal_balls"] == 0
        # The ball is in unknown category (total legals = 1)
        assert venue_data["unknown"]["legal_balls"] == 1
        assert venue_data["unknown"]["runs"] == 4


class TestComputeVenueShrinkage:
    """Test venue shrinkage computation."""

    def test_no_data_returns_none(self):
        """No data should return None for shrinkage factor."""
        shrinkage = compute_venue_shrinkage([])
        assert shrinkage is None

    def test_single_venue_returns_one(self):
        """Single venue should return shrinkage=1 (no shrinkage needed)."""
        venue_data = [
            {"venue": "A", "value": 5.0},
        ]
        shrinkage = compute_venue_shrinkage(venue_data)
        # With single observation, variance is 0, so shrinkage -> 1
        assert shrinkage == pytest.approx(1.0, abs=0.01)

    def test_multiple_venues_with_high_variance_shrinks_toward_mean(self):
        """Multiple venues with high variance should shrink toward overall mean."""
        venue_data = [
            {"venue": "A", "value": 20.0},  # Very high
            {"venue": "B", "value": 5.0},
            {"venue": "C", "value": 5.0},
            {"venue": "D", "value": 5.0},
            {"venue": "E", "value": 5.0},  # Most venues around 5
        ]
        
        shrinkage = compute_venue_shrinkage(venue_data)
        # Shrinkage should be < 1 because A is an outlier
        assert shrinkage < 1.0
        assert shrinkage > 0.0

    def test_known_venue_improves_after_shrinkage(self):
        """A known recurring venue's estimate should be closer to shrunk value."""
        # Simulate 5 venues: A (recurring), B-E (sporadic)
        venue_data = [
            {"venue": "A", "value": 10.0},
            {"venue": "A", "value": 10.0},
            {"venue": "A", "value": 10.0},
            {"venue": "B", "value": 25.0},
            {"venue": "C", "value": 25.0},
            {"venue": "D", "value": 25.0},
        ]
        
        # Aggregate by venue first
        from collections import defaultdict
        VenueAgg = defaultdict(list)
        for d in venue_data:
            VenueAgg[d["venue"]].append(d["value"])
        
        venue_means = {v: sum(vals)/len(vals) for v, vals in VenueAgg.items()}
        overall_mean = np.mean(list(venue_means.values()))
        
        shrinkage = compute_venue_shrinkage(venue_data)
        
        # A (recurring) should have better shrinkage toward overall mean
        original_A = venue_means["A"]
        shrunk_A = overall_mean + shrinkage * (original_A - overall_mean)
        
        # The shrunk estimate should be closer to overall mean than original
        assert abs(shrunk_A - overall_mean) < abs(original_A - overall_mean)


class TestFitVenueHierarchicalModel:
    """Test hierarchical model fitting for venue targets."""

    def test_empty_returns_empty_results(self):
        """Empty input should return empty model."""
        docs = []
        model = fit_venue_hierarchical_model(docs)
        
        assert model == {
            "status": "EMPTY_DOCS",
            "overall_baseline": None,
            "venue_estimates": {},
            "shrinkage_factors": {},
        }

    def test_single_venue_estimate(self):
        """Single venue with multiple matches should compute estimate."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Ground",
                },
                "innings": [
                    {
                        "team": "A",
                        "overs": [
                            {"over": 0, "deliveries": [
                                {"batter": "P1", "bowler": "Q1", "runs": {"batter": 6, "extras": 0, "total": 6}},
                            ]},
                        ],
                    },
                ],
            },
        ]
        
        model = fit_venue_hierarchical_model(docs)
        
        assert model["status"] == "OK"
        assert model["overall_baseline"] == pytest.approx(6.0)
        assert model["venue_estimates"]["Ground"] == pytest.approx(6.0)
        assert model["shrinkage_factors"]["Ground"] == pytest.approx(1 / 3)

    def test_multiple_venues_with_shrinkage(self):
        """Multiple venues should compute shrinkage and improved estimates."""
        docs = [
            {
                "info": {"match_type": "T20", "dates": ["2025-01-01"], "teams": ["A", "B"], "venue": "High"},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": "P1", "bowler": "Q1", "runs": {"batter": 20, "extras": 0, "total": 20}}]}]}],
            },
            {
                "info": {"match_type": "T20", "dates": ["2025-01-01"], "teams": ["A", "B"], "venue": "Low"},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": "P1", "bowler": "Q1", "runs": {"batter": 0, "extras": 0, "total": 0}}]}]}],
            },
            {
                "info": {"match_type": "T20", "dates": ["2025-01-01"], "teams": ["A", "B"], "venue": "Low"},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": "P1", "bowler": "Q1", "runs": {"batter": 0, "extras": 0, "total": 0}}]}]}],
            },
        ]
        
        model = fit_venue_hierarchical_model(docs)
        
        assert model["status"] == "OK"
        # Overall baseline ~6.67 (20+0+0)/3
        # High venue: 20, should be shrunk toward baseline
        # Low venue: 0, should be shrunk toward baseline
        assert model["overall_baseline"] == pytest.approx(6.67, abs=0.1)
        shrinkage = model["shrinkage_factors"]["High"]
        assert shrinkage < 1.0  # High variance venue
        # Shrunk estimate for High: baseline + shrinkage*(20 - baseline)
        shrunk_high = model["venue_estimates"]["High"]
        assert 6.67 < shrunk_high < 20  # Between baseline and original

    def test_unseen_venue_fallback(self):
        """Unseen venue should fall back to baseline."""
        docs = [
            {
                "info": {"match_type": "T20", "dates": ["2025-01-01"], "teams": ["A", "B"], "venue": "Known"},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [{"batter": "P1", "bowler": "Q1", "runs": {"batter": 10, "extras": 0, "total": 10}}]}]}],
            },
        ]
        
        model = fit_venue_hierarchical_model(docs)
        
        # Unseen venue should get baseline estimate
        assert model["status"] == "OK"
        baseline = model["overall_baseline"]
        
        # Simulate querying unseen venue
        unseen_est = model["venue_estimates"].get("Unseen", baseline)
        assert unseen_est == pytest.approx(baseline)


class TestWalkForwardEvaluation:
    """Test walk-forward evaluation by date."""

    def test_empty_docs_return_empty(self):
        """Empty docs should return empty evaluation."""
        docs = []
        eval_results = VenueTargets(docs).walk_forward_evaluation()
        
        assert eval_results["status"] == "EMPTY_DOCS"
        assert eval_results["targets"] == []

    def test_single_match_evaluation(self):
        """Single match should evaluate with no holdout."""
        docs = [
            {
                "info": {
                    "match_type": "T20",
                    "dates": ["2025-01-01"],
                    "teams": ["A", "B"],
                    "venue": "Ground",
                },
                "innings": [
                    {"team": "A", "overs": [{"over": 0, "deliveries": [
                        {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                    ]}]}],
            },
        ]
        
        eval_results = VenueTargets(docs).walk_forward_evaluation()
        
        assert eval_results["status"] == "OK"
        assert len(eval_results["targets"]) == 1
        assert eval_results["targets"][0]["date"] == "2025-01-01"
        assert eval_results["targets"][0]["venue"] == "Ground"

    def test_multiple_matches_holdout_comparison(self):
        """Multiple matches should provide holdout comparison."""
        docs = [
            {
                "info": {"match_type": "T20", "dates": ["2025-01-01"], "teams": ["A", "B"], "venue": "Ground"},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [
                    {"batter": "P1", "bowler": "Q1", "runs": {"batter": 4, "extras": 0, "total": 4}},
                ]}]}],
            },
            {
                "info": {"match_type": "T20", "dates": ["2025-01-02"], "teams": ["A", "B"], "venue": "Ground"},
                "innings": [{"team": "A", "overs": [{"over": 0, "deliveries": [
                    {"batter": "P2", "bowler": "Q2", "runs": {"batter": 6, "extras": 0, "total": 6}},
                ]}]}],
            },
        ]
        
        eval_results = VenueTargets(docs).walk_forward_evaluation()
        
        assert eval_results["status"] == "OK"
        assert len(eval_results["targets"]) == 2
        
        # First match: no holdout, just training
        assert eval_results["targets"][0]["train"] is True
        # Second match: holdout with venue model
        assert eval_results["targets"][1]["holdout"] is True
        assert "mae" in eval_results["targets"][1]
