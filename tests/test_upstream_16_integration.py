"""Tests for the 16-repository upstream research integrations (zero external deps)."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gl_engine.intelligence.chart_specs import (
    bar_spec,
    boxplot_spec,
    dual_axes_spec,
    histogram_spec,
    scatter_spec,
)
from gl_engine.intelligence.cohort_contrast import compare_cohorts
from gl_engine.intelligence.elo_par import (
    benchmark_elo_par_chronological,
    build_elo_ratings,
    build_par_table,
    elo_diff_feature,
    ground_key,
    par_for,
)
from gl_engine.intelligence.order_sequence import (
    extract_batting_order,
    extract_bowling_order,
    player_order_profiles,
)
from gl_engine.intelligence.pressure_metrics import (
    dot_ball_streaks,
    first_boundary_ball,
    phase_name_1based,
    pressure_metrics_for_sequence,
)
from gl_engine.intelligence.research_graph import (
    ResearchStateGraph,
    chase_search,
    find_matches,
    run_cricket_research_pipeline,
)
from gl_engine.intelligence.validated_query_memory import (
    ValidatedQueryMemory,
    quote_sql_identifier,
    quote_sql_string,
    validate_read_only_sql,
)


def _sample_matches():
    def _mk(date, t1, t2, venue, r1, r2, winner, b1="A", b2="B"):
        return {
            "info": {
                "dates": [date],
                "teams": [t1, t2],
                "venue": venue,
                "season": date[:4],
                "gender": "male",
                "match_type": "T20",
                "overs": 20,
                "balls_per_over": 6,
                "event": {"name": "Big Bash League"},
                "outcome": {"winner": winner},
                "registry": {"people": {"A": "id_a", "B": "id_b", "C": "id_c", "D": "id_d"}},
            },
            "innings": [
                {
                    "team": t1,
                    "overs": [
                        {
                            "over": 0,
                            "deliveries": [
                                {"batter": b1, "non_striker": "C", "bowler": b2, "runs": {"batter": 0, "total": 0}},
                                {"batter": b1, "non_striker": "C", "bowler": b2, "runs": {"batter": 0, "total": 0}},
                                {"batter": b1, "non_striker": "C", "bowler": b2, "runs": {"batter": 0, "total": 0}},
                                {"batter": b1, "non_striker": "C", "bowler": b2, "runs": {"batter": 4, "total": 4}},
                                {"batter": "C", "non_striker": b1, "bowler": b2, "runs": {"batter": r1 - 4, "total": r1 - 4}},
                            ],
                        },
                        {
                            "over": 19,
                            "deliveries": [
                                {"batter": "C", "non_striker": b1, "bowler": "D", "runs": {"batter": 0, "total": 0}},
                            ],
                        },
                    ],
                },
                {
                    "team": t2,
                    "overs": [
                        {
                            "over": 0,
                            "deliveries": [
                                {"batter": b2, "non_striker": "D", "bowler": b1, "runs": {"batter": r2, "total": r2}},
                            ],
                        }
                    ],
                },
            ],
        }

    return [
        _mk("2025-12-01", "Team A", "Team B", "Perth Stadium, Perth", 180, 150, "Team A"),
        _mk("2025-12-05", "Team A", "Team B", "Perth Stadium", 185, 160, "Team A"),
        _mk("2025-12-10", "Team A", "Team B", "MCG, Melbourne", 150, 151, "Team B"),
        _mk("2025-12-15", "Team A", "Team B", "MCG, Melbourne", 155, 156, "Team B"),
        _mk("2025-12-20", "Team A", "Team B", "Perth Stadium, Australia", 190, 170, "Team A"),
    ]


def test_elo_par_chronological_and_ground_key():
    assert ground_key("Perth Stadium, Perth, Australia") == "perth stadium"
    ms = _sample_matches()
    ratings = build_elo_ratings(ms, before="2025-12-18")
    assert "20" in ratings
    r_a, g_a = ratings["20"]["team a"]
    r_b, g_b = ratings["20"]["team b"]
    assert g_a == 4 and g_b == 4
    assert abs((r_a + r_b) - 3000.0) < 1e-9
    assert abs(elo_diff_feature(1600, 0, 1500, 0)) == 0.0

    pt = build_par_table(ms, before="2025-12-18", shrink_k=5.0)
    assert pt["unique_grounds"] == 2  # Perth variants merged + MCG
    assert par_for(pt, "Perth Stadium, WA", "bbl") > par_for(pt, "MCG", "bbl")
    bench = benchmark_elo_par_chronological(ms, warmup_matches=1)
    assert bench["evaluated_elo_matches"] == 4
    assert bench["evaluated_par_matches"] == 4


def test_order_sequence_matches_window_semantics():
    ms = _sample_matches()
    inn = ms[0]["innings"][0]
    assert extract_batting_order(inn) == {"A": 1, "C": 2}
    assert extract_bowling_order(inn) == {"B": 1, "D": 2}
    profs = player_order_profiles(ms, before="2025-12-30")
    assert profs["id_a"]["top3_rate"] == 1.0
    assert profs["id_d"]["death_ball_share"] == 1.0


def test_pressure_metrics_and_1based_phases():
    assert first_boundary_ball([0, 1, 2, 4, 6]) == 4
    assert first_boundary_ball([0, 1, 2]) is None
    assert dot_ball_streaks([0, 0, 0, 4, 0, 0]) == [3, 2]
    pm = pressure_metrics_for_sequence([0, 0, 0, 4, 0, 1])
    assert pm["max_dot_streak"] == 3
    assert pm["pressure_streaks_3plus"] == 1
    assert phase_name_1based(6, 20) == "powerplay (1-6)"
    assert phase_name_1based(20, 20) == "death (16-20)"


def test_cohort_contrast_reports_contrary_and_guards_small_n():
    rows = [
        {"match_id": "1", "venue": "A", "runs": 200},
        {"match_id": "2", "venue": "A", "runs": 140},  # contrary
        {"match_id": "3", "venue": "B", "runs": 145},
        {"match_id": "4", "venue": "B", "runs": 185},  # contrary
    ]
    res = compare_cohorts(rows, "runs", lambda r: r["venue"] == "A", lambda r: r["venue"] == "B")
    assert res["overall"]["status"] == "DESCRIPTIVE_CONTRAST_ONLY"
    assert res["overall"]["contrary_count_a"] == 1
    assert res["overall"]["contrary_count_b"] == 1
    assert res["overall"]["causal_claim"] is False

    tiny = compare_cohorts(rows[:2], "runs", lambda r: r["venue"] == "A", lambda r: r["venue"] == "B")
    assert tiny["overall"]["status"] == "INSUFFICIENT_EVIDENCE"


def test_sql_guard_and_validated_query_memory(tmp_path: Path):
    assert quote_sql_string("O'Connor") == "'O''Connor'"
    assert quote_sql_identifier('col"1') == '"col""1"'
    ok = validate_read_only_sql("SELECT player_id, runs FROM batting WHERE name = 'drop table' LIMIT 10;")
    assert ok["read_only"] is True
    for bad in [
        "DROP TABLE batting",
        "SELECT 1; SELECT 2",
        "WITH x AS (SELECT 1) DELETE FROM batting",
        "COPY batting TO '/tmp/x.csv'",
        "PRAGMA version",
    ]:
        with pytest.raises(ValueError):
            validate_read_only_sql(bad)

    mem = ValidatedQueryMemory(tmp_path / "q.json")
    with pytest.raises(ValueError):
        mem.save(name="unverified", question="q", sql="SELECT 1", verified_by_execution=False)
    r1 = mem.save(name="top_bat", question="top bbl batters", sql="SELECT 1", verified_by_execution=True)
    r2 = mem.save(name="top_bat_dup", question="dup", sql="SELECT 1;", verified_by_execution=True)
    assert r1["status"] == "SAVED" and r2["status"] == "ALREADY_EXISTS"
    assert len(mem.search("bbl batters")) == 1


def test_chart_specs_include_provenance():
    h = histogram_spec([10, 20, 30], title="Scores")
    b = boxplot_spec({"A": [10, 20]}, title="Box")
    s = scatter_spec([{"name": "X", "x": 1, "y": 2}], title="Scat", x_key="x", y_key="y")
    d = dual_axes_spec(["a", "b"], [1, 2], [3, 4], title="Dual")
    br = bar_spec(["a", "b"], [10, 20], title="Bar")
    for spec in (h, b, s, d, br):
        assert spec["schema_target"] == "antvis/mcp-server-chart"
        assert "provenance" in spec and spec["provenance"]["formula"]


def test_research_graph_and_cricsheet_search():
    ms = _sample_matches()
    found = find_matches(ms, venue="Perth", limit=5)
    assert found["total"] == 3
    ch = chase_search(ms, second_innings_result="won", min_wickets_remaining=10)
    assert ch["total"] == 2
    out = run_cricket_research_pipeline(ms, before="2025-12-30", team_a="Team A", team_b="Team B", venue="Perth Stadium")
    assert out["terminated_cleanly"] is True
    assert out["steps_executed"] == 6
    assert len(out["receipts"]) == 6
    assert out["state"]["mlflow_run"]["schema"] == "disha.mlflow-run.v1"

    g = ResearchStateGraph("cond")
    g.add_node("start", lambda s: {"go": s["x"] > 0}).add_node("pos", lambda s: {"r": "POS"}).add_node("neg", lambda s: {"r": "NEG"})
    g.add_conditional_edge("start", lambda s: "pos" if s["go"] else "neg")
    assert g.run({"x": -1})["state"]["r"] == "NEG"
