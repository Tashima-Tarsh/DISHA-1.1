import numpy as np

from gl_engine.intelligence.bbl_player_validation import (
    cvc_validation, hidden_trump_metrics, joint_correlation_validation,
)


def fixture(seed=42):
    rng = np.random.default_rng(seed)
    ids = [f"p{i}" for i in range(22)]
    samples = rng.normal(40, 15, size=(100, 22))
    actual = {pid: float(value) for pid, value in zip(ids, samples.mean(axis=0) + np.arange(22) - 10)}
    return {"match_id": "test", "player_ids": ids, "samples": samples.tolist(), "actual_fantasy": actual}


def test_hidden_definition_uses_predictions_not_hindsight():
    data = fixture()
    result = hidden_trump_metrics([data])
    assert result["hidden_players"] == 11
    changed = dict(data)
    changed["actual_fantasy"] = dict(reversed(list(data["actual_fantasy"].items())))
    # Prediction-ranked cohort membership is invariant to outcome relabelling.
    from gl_engine.intelligence.bbl_player_validation import match_baselines
    assert match_baselines(data)["hidden"] == match_baselines(changed)["hidden"]
    assert result["contest_value_proven"] is False


def test_joint_and_cvc_return_explicit_uncertainty_limits():
    data = fixture()
    joint = joint_correlation_validation([data])
    captaincy = cvc_validation([data])
    assert joint["eligible_pairs"] == 0
    assert joint["joint_correlation_validated"] is False
    assert captaincy["captain_vice_multiplier_arithmetic_max_error"] == 0
    assert captaincy["contest_rank_validation"] is False
    assert len(captaincy["oracle_regret_ci95"]) == 2


def test_random_cvc_baseline_matches_all_distinct_ordered_assignments():
    import pytest
    data=fixture()
    actual=np.asarray([data["actual_fantasy"][pid] for pid in data["player_ids"]])
    expected=np.mean([actual[i]+.5*actual[j] for i in range(22) for j in range(22) if i!=j])
    oracle=np.sort(actual)[-1]+.5*np.sort(actual)[-2]
    assert cvc_validation([data])["mean_random_cvc_regret"]==pytest.approx(oracle-expected)
    assert hidden_trump_metrics([data])["ownership_based_classification_validated"] is False


def test_pair_canonicalization_and_duplicate_match_rejection():
    import pytest
    rows=[]
    for i in range(3):
        d=fixture(seed=42+i)
        d["match_id"]=str(i)
        if i==1:
            d["player_ids"]=d["player_ids"][::-1]
            d["samples"]=np.asarray(d["samples"])[:,::-1].tolist()
        rows.append(d)
    result=joint_correlation_validation(rows)
    assert result["eligible_pairs"]==231
    assert all(r["matches"]==3 and r["players"]==sorted(r["players"]) for r in result["pairs"])
    for evaluate in (cvc_validation,hidden_trump_metrics,joint_correlation_validation):
        with pytest.raises(ValueError,match="Unique"):
            evaluate(rows+[rows[0]])
    with pytest.raises(ValueError,match="three"):
        joint_correlation_validation(rows,minimum_matches=2)
