"""Bounded runtime contracts; test distributions are never match evidence."""
from datetime import date
import hashlib
import io
import json

import numpy as np
import pytest

from gl_engine.intelligence import matchday_candidates as candidates
from gl_engine.intelligence import matchday_research_methods as methods


def dist(index):
    p = [0.] * 9
    p[index] = 1.
    return p


def action(index, free=None):
    return {"regular": dist(index), "free_hit": dist(index if free is None else free)}


def test_mdp_real_state_transitions_and_choice():
    kwargs = dict(balls_remaining=1, runs_required=4, wickets_remaining=1, free_hit=False)
    result = methods.chase_mdp({"dot": action(0), "four": action(4)}, objective="maximize_chase", **kwargs)
    assert result["selected_action"] == "four"
    assert result["chase_probability_conditional"] == 1
    assert methods.chase_mdp({"dot": action(0), "four": action(4)}, **kwargs)["chase_probability_conditional"] == 0
    assert methods.chase_mdp({"wide": action(7)}, **kwargs)["chase_probability_conditional"] == 1
    assert methods.chase_mdp({"wicket": action(6, 0)}, **kwargs)["chase_probability_conditional"] == 0


def test_mdp_free_hit_and_terminal():
    assert methods.chase_mdp({"extra": action(8, 4)}, balls_remaining=1, runs_required=5, wickets_remaining=1)["chase_probability_conditional"] == 1
    with pytest.raises(ValueError):
        methods.chase_mdp({"invalid": action(6)}, balls_remaining=1, runs_required=1, wickets_remaining=1)
    assert methods.chase_mdp({"dot": action(0)}, balls_remaining=0, runs_required=0, wickets_remaining=0)["chase_probability_conditional"] == 1


def test_bayesian_and_importance_diagnostics():
    assert methods.dirichlet_posterior([3, 1], [1, 1])["predictive_probability"] == [2/3, 1/3]
    result = methods.importance_sampling([0, 1], [1, 1])
    assert result["estimate"] == 0.5
    assert result["effective_sample_size"] == 2
    with pytest.raises(ValueError):
        methods.importance_sampling([1, 0], [-1, 2])


def test_specialists_use_actual_joint_draws_and_no_rank_claim():
    ids = [str(i) for i in range(22)]
    draws = np.arange(44).reshape(2, 22).tolist()
    r = methods.specialists({"player_ids": ids, "joint_samples": draws})
    assert r["expectation_agent"]["means"]["0"] == 11
    assert r["consensus_agent"]["pareto_nondominated_players"] == ["21"]
    assert r["rank_probability"] is None
    assert r["trained_multi_agent_model"] is False


def test_candidate_binding_catalog_and_cutoffs():
    r = candidates.registry()
    assert len(r) == 5
    assert candidates.catalog()["incumbent_default"] is True
    with pytest.raises(ValueError):
        candidates.select("all-t20-male-20261221", gender="female", match_format="T20",
                          competition="IPL", match_date=date(2026,12,22))
    with pytest.raises(ValueError):
        candidates.select("all-t20-male-20261221", gender="male", match_format="T20",
                          competition="IPL", match_date=date(2026,12,19))
    with pytest.raises(ValueError):
        candidates.select("bbl-male-c003-20261221", gender="male", match_format="T20",
                          competition="IPL", match_date=date(2026,12,22))
    assert candidates.select("bbl-male-c003-20261221", gender="male", match_format="T20",
                           competition="Big Bash League", match_date=date(2026,12,22))["competition"] == "BBL"


def test_hash_mismatch_never_materializes(tmp_path):
    payload = b'{"a":1}'
    spec = {"uri":"s3://disha11-cricket-data-prod/gl_research/runs/retraining/test/model.json",
            "sha256":hashlib.sha256(payload).hexdigest(),"archive_sha256":"a"*64,"bytes":len(payload)}
    class S3:
        def get_object(self, **kwargs):
            return {"Body": io.BytesIO(b'{"a":2}'), "ContentLength":len(payload)}
    p = tmp_path / "candidate.json"
    with pytest.raises(ValueError, match="digest"):
        candidates._download(S3(), spec, p)
    assert not p.exists()

def test_automatic_uses_scope_and_cutoff():
    assert candidates.automatic("male", "T20", "BBL", date(2026,12,22)) == "bbl-male-c003-20261221"
    assert candidates.automatic("male", "IT20", "India international", date(2026,12,22)) == "all-t20-male-20261221"
    assert candidates.automatic("female", "ODI", "India international", date(2026,12,22)) == "all-odi-female-20261221"
    assert candidates.automatic("male", "T20", "BBL", date(2026,12,18)) is None
