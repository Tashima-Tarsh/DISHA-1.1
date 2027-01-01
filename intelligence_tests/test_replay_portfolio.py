from gl_engine.intelligence.replay_portfolio import candidate_teams, portfolio_outcome


def candidate(c="A", vc="B", c_pct=1, vc_pct=1, players=None, score=100):
    return {"c": c, "vc": vc, "c_team": c, "vc_team": vc,
            "c_pct": c_pct, "vc_pct": vc_pct,
            "players": players or list("abcdefghijk"), "max": score, "p95": score, "p99": score}


def test_cross_team_and_caps_are_explicit_not_implicit_same_team_gate():
    candidates = [candidate(c="A", vc="B"), candidate(c="C", vc="D", score=90)]
    assert len(candidate_teams(candidates, max_c=5, max_vc=5)) == 2
    assert len(candidate_teams(candidates, require_same_team=True)) == 0


def test_exposure_cap_is_applied_to_each_player():
    candidates = [candidate(c="A", vc="B", players=list("abcdefghijk"), score=100),
                  candidate(c="C", vc="D", players=list("abcdefghijk"), score=90),
                  candidate(c="E", vc="F", players=list("lmnopqrstuv"), score=80)]
    selected = candidate_teams(candidates, max_exposure=1, max_teams=3)
    assert [team["c"] for team in selected] == ["A", "E"]


def test_outcome_reports_upper_bound_not_rank_probability():
    actual = {name: float(index) for index, name in enumerate("abcdefghijk")}
    actual.update({name: float(index) for index, name in enumerate("lmnopqrstuv")})
    winner = {"c": "k", "vc": "j", "players": list("abcdefghijk")}
    outcome = portfolio_outcome([candidate()], actual, winner)
    assert outcome["best_actual_cvc_upper_bound"] == 69.5
    assert outcome["rank1_cvc_hits"] == 0
