import hashlib
import json

from gl_engine.intelligence.diagnostics import clear_cache, load_artifact, validate_artifact


class S3:
    def __init__(self, document):
        self.document = document
        self.calls = 0

    def get_object(self, **kwargs):
        self.calls += 1
        document = self.document
        return {"Body": type("Body", (), {"read": lambda self: json.dumps(document).encode()})()}


def test_shap_artifact_validation_and_cache():
    clear_cache()
    document = {"status": "MODEL_BEHAVIOR_EXPLANATION_NOT_ACCURACY_OR_CAUSALITY",
                "shap_shape": [2, 43, 9], "feature_effects": [{"feature": "a", "mean_abs_shap": 1.0}],
                "model_sha256": "a" * 64, "sample_sha256": "b" * 64}
    client = S3(document)
    first = load_artifact(client, "bucket", "gl_research/quality_audits/example.json", "explainability", now=1)
    second = load_artifact(client, "bucket", "gl_research/quality_audits/example.json", "explainability", now=2)
    assert first == second and client.calls == 1
    assert len(first["artifact_sha256"]) == 64


def test_drift_artifact_rejects_missing_schema():
    try:
        validate_artifact({"status": "x"}, "drift")
        assert False
    except ValueError:
        pass
