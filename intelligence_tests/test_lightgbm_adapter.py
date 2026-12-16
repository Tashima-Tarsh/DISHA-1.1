import hashlib
import json

import numpy as np
import pytest

from gl_engine.intelligence.delivery import OUTCOMES
from gl_engine.intelligence.lightgbm_adapter import LightGBMDeliveryAdapter


class Booster:
    def __init__(self, probabilities=None):
        self.probabilities = probabilities or list(range(1, 10))

    def num_feature(self):
        return 43

    def feature_name(self):
        return [f"f{i}" for i in range(43)]

    def predict(self, values):
        assert values.shape == (1, 43)
        return self.probabilities


def artifact():
    text = "checked booster"
    return {"schema_version": 1, "status": "RESEARCH_CANDIDATE_NOT_PROMOTED",
            "model_type": "lightgbm_text_booster", "feature_names": [f"f{i}" for i in range(43)],
            "classes": OUTCOMES.copy(), "booster": text, "booster_sha256": hashlib.sha256(text.encode()).hexdigest(),
            "dataset_sha256": "a" * 64}


def snapshot():
    return {f"f{i}": float(i) for i in range(43)}


def test_class_mapping_normalization_and_reproducibility():
    model = LightGBMDeliveryAdapter(artifact(), booster=Booster())
    first = model.predict(snapshot())
    second = model.predict(snapshot())
    np.testing.assert_array_equal(first, second)
    assert np.isclose(first.sum(), 1)
    np.testing.assert_allclose(first, np.arange(1, 10) / 45)


def test_free_hit_is_normalized_without_wickets():
    model = LightGBMDeliveryAdapter(artifact(), booster=Booster())
    probabilities = model.predict(snapshot(), free_hit=True)
    assert probabilities[OUTCOMES.index("WICKET")] > 0
    assert np.isclose(probabilities.sum(), 1)
    joint = model.dismissal_probabilities(snapshot(), free_hit=True)
    assert joint["run out"] > 0
    assert all(joint[kind] == 0 for kind in joint if kind != "run out")


def test_missing_future_and_invalid_features_fail_closed():
    model = LightGBMDeliveryAdapter(artifact(), booster=Booster())
    with pytest.raises(ValueError, match="missing"):
        model.predict({})
    with pytest.raises(ValueError, match="finite"):
        model.predict({**snapshot(), "f1": float("nan")})
    with pytest.raises(ValueError, match="snapshot"):
        model(batter_id="a", bowler_id="b", phase="MIDDLE", legal_balls=0, runs=0,
              wickets=0, target=None, free_hit=False, venue="v", innings=1)
    with pytest.raises(ValueError, match="Unsupported dynamic"):
        model(feature_snapshot=snapshot(), batter_id="a", bowler_id="b", phase="MIDDLE",
              legal_balls=0, runs=0, wickets=0, target=None, free_hit=False, venue="v", innings=1,
              future_match_score=100)


def test_artifact_integrity_and_class_contract():
    data = artifact()
    data["classes"] = ["UNKNOWN", *OUTCOMES[1:]]
    with pytest.raises(ValueError, match="mapping"):
        LightGBMDeliveryAdapter(data, booster=Booster())
    data = artifact()
    data["classes"] = ["0", "1", "2", "3", "4", "6", "NO_BALL", "WICKET", "WIDE"]
    model = LightGBMDeliveryAdapter(data, booster=Booster())
    np.testing.assert_allclose(model.predict(snapshot()), np.array([1,2,3,4,5,6,8,9,7]) / 45)
    data = artifact()
    data["booster_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="checksum"):
        LightGBMDeliveryAdapter(data, booster=Booster())
    with pytest.raises(ValueError, match="invalid probability mass"):
        LightGBMDeliveryAdapter(artifact(), booster=Booster([0] * 9)).predict(snapshot())
    with pytest.raises(ValueError, match="invalid probabilities"):
        LightGBMDeliveryAdapter(artifact(), booster=Booster([float("nan")] * 9)).predict(snapshot())
    class WrongFeatures(Booster):
        def feature_name(self):
            return list(reversed(super().feature_name()))
    with pytest.raises(ValueError, match="schema"):
        LightGBMDeliveryAdapter(artifact(), booster=WrongFeatures())


def test_feature_rebinding_requires_exact_schema_and_preserves_predictions(tmp_path):
    import pandas as pd
    from gl_engine.intelligence.lightgbm_adapter import rebind_feature_names
    import lightgbm as lgb
    names = [f"f{i}" for i in range(43)]
    frame = pd.DataFrame(np.random.default_rng(42).normal(size=(90, 43)), columns=names)
    target = np.arange(90) % 9
    booster = lgb.LGBMClassifier(n_estimators=2, num_leaves=3, min_child_samples=1, verbosity=-1).fit(frame, target).booster_
    text = booster.model_to_string(num_iteration=booster.current_iteration())
    marker = "feature_names=" + " ".join(names)
    text = text.replace(marker, "feature_names=" + " ".join(f"Column_{i}" for i in range(43)))
    data = artifact()
    data["feature_names"] = names
    data["booster"] = text
    data["booster_sha256"] = hashlib.sha256(text.encode()).hexdigest()
    data["classes"] = OUTCOMES.copy()
    path = tmp_path / "features.parquet"
    frame.to_parquet(path, index=False)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    data["dataset_sha256"] = digest
    repaired = rebind_feature_names(data, path, source_sha256=digest)
    model = LightGBMDeliveryAdapter(repaired)
    snapshot = dict(zip(names, frame.iloc[0]))
    expected = booster.predict(frame.iloc[:1].to_numpy(dtype=float)).reshape(-1)
    np.testing.assert_array_equal(model.predict(snapshot), expected / expected.sum())
    with pytest.raises(ValueError, match="checksum"):
        rebind_feature_names(data, path, source_sha256="0" * 64)


def test_real_candidate_when_research_artifact_is_available():
    from pathlib import Path
    import pandas as pd
    path = Path("var/research/corrected-t20-candidate.json")
    features = Path("var/research/corrected-t20-features.parquet")
    if not path.exists() or not features.exists():
        pytest.skip("Versioned research artifact not present in this checkout")
    import hashlib
    import lightgbm as lgb
    from gl_engine.intelligence.lightgbm_adapter import load_candidate, rebind_feature_names
    artifact = json.loads(path.read_text())
    if lgb.Booster(model_str=artifact["booster"]).feature_name() == [f"Column_{i}" for i in range(43)]:
        artifact = rebind_feature_names(artifact, features, source_sha256=hashlib.sha256(features.read_bytes()).hexdigest())
        model = LightGBMDeliveryAdapter(artifact)
    else:
        model = load_candidate(path)
    frame = pd.read_parquet(features, columns=model.feature_names)
    rows = frame.iloc[:20].to_numpy(dtype=float)
    direct = np.asarray(model.booster.predict(rows))
    order = [model.artifact["classes"].index(c) for c in OUTCOMES]
    adapted = np.stack([model.predict(dict(zip(model.feature_names, row))) for row in rows])
    np.testing.assert_allclose(adapted, direct[:, order])
    np.testing.assert_allclose(adapted.sum(axis=1), 1)
