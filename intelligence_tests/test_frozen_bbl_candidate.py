import numpy as np
import pytest

from scripts.evaluate_frozen_bbl_candidate import frozen_candidate_rows, frozen_vector
from gl_engine.intelligence.delivery import OUTCOMES


def artifact():
    return {"frozen_model": {"features": ["a", "b"], "classes": list(range(len(OUTCOMES))),
                              "coef": np.zeros((len(OUTCOMES), 2)).tolist(),
                              "intercept": np.zeros(len(OUTCOMES)).tolist(), "temperature": 1.0}}


def test_frozen_artifact_contract_rejects_missing_or_wrong_shape():
    model, names, coefficients, intercept = frozen_candidate_rows(artifact())
    assert names == ["a", "b"] and coefficients.shape == (len(OUTCOMES), 2)
    with pytest.raises(ValueError, match="required"):
        frozen_candidate_rows({})
    with pytest.raises(ValueError, match="shape"):
        bad = artifact()
        bad["frozen_model"]["coef"] = [[0.0]]
        frozen_candidate_rows(bad)


def test_frozen_dict_vectorizer_categorical_and_numeric_mapping():
    vector = frozen_vector({"batter": "player-1", "phase": "POWERPLAY", "numeric": 2},
                           ["batter=player-1", "batter=other", "phase=POWERPLAY", "numeric"])
    assert vector.tolist() == [1.0, 0.0, 1.0, 2.0]
    assert frozen_vector({"batter": "unknown"}, ["batter=known"]).sum() == 0
    with pytest.raises(ValueError, match="numeric"):
        frozen_vector({"unknown_numeric": 1}, ["known"])


def test_duplicate_features_and_wrong_classes_fail_closed():
    bad = artifact()
    bad["frozen_model"]["features"] = ["a", "a"]
    with pytest.raises(ValueError):
        frozen_candidate_rows(bad)
    bad = artifact()
    bad["frozen_model"]["classes"] = list(reversed(bad["frozen_model"]["classes"]))
    with pytest.raises(ValueError):
        frozen_candidate_rows(bad)
