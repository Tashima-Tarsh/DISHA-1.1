import json
from pathlib import Path
import pytest

from gl_engine.intelligence.full_match_calibration import RateCalibratedDeliveryModel
from gl_engine.intelligence.research_execution import execute_research


def test_rate_calibration_preserves_free_hit_wicket_exclusion():
    class Model:
        match_format = "T20"
        artifact = {}
        index = set()
        def __call__(self, **context):
            import numpy as np
            return np.array([.8, 0, 0, 0, .1, 0, 0, .05, .05])

    model = RateCalibratedDeliveryModel(Model(), {"POWERPLAY": {"expected_runs": 1.5, "wicket_rate": .1}})
    assert model(phase="POWERPLAY", free_hit=True)[6] == 0


def test_population_prior_requires_t20_and_predates_cutoff():
    from gl_engine.intelligence import research_execution as execution
    from intelligence_tests.test_shared_research_execution import S3, fixture
    from tests._patch_free import patch

    class Evidence:
        data = {"as_of": "2024-01-01", "archive_sha256": "same"}
        def opportunities(self, ids, opponents, all_observed_innings=False):
            import numpy as np
            return np.zeros((len(ids), len(ids))), [1.0 / len(ids)] * len(ids)

    class Model:
        match_format = "T20"
        index = set()
        artifact = {"gender": "female", "archive_sha256": "same", "as_of": "2024-01-01"}

    doc = fixture(fmt="T20")
    with patch.object(execution, "load_model_from_s3", return_value=Model()), patch.object(execution, "load_evidence_from_s3", return_value=Evidence()), patch.object(execution.CricketEvidenceWarehouse, "retrieve", return_value={"counts": {"eligible_matches": 1}}):
        with pytest.raises(ValueError, match="Population prior must predate fixture cutoff"):
            execute_research(S3({"fixture.json": json.dumps(doc)}), "bucket", {
                "fixture": "fixture.json", "model_key": "model.json", "evidence_key": "evidence.json",
                "forecast_cutoff": "2024-06-01", "n_sims": 1}, "owner")


def test_model_execution_requires_model_before_cutoff():
    from gl_engine.intelligence import research_execution
    from intelligence_tests.test_shared_research_execution import S3, fixture
    from gl_engine.intelligence import research_execution as execution

    class Evidence:
        data = {"as_of": "2025-01-01", "archive_sha256": "same"}

    class Model:
        match_format = "ODI"
        artifact = {"gender": "female", "archive_sha256": "same", "as_of": "2026-01-01"}

    doc = fixture()
    from tests._patch_free import patch
    with patch.object(execution, "load_model_from_s3", return_value=Model()), patch.object(execution, "load_evidence_from_s3", return_value=Evidence()), patch.object(execution.CricketEvidenceWarehouse, "retrieve", return_value={"counts": {"eligible_matches": 1}}):
        with pytest.raises(ValueError, match="Model must predate"):
            execute_research(S3({"fixture.json": json.dumps(doc)}), "bucket", {
                "fixture": "fixture.json", "model_key": "model.json", "evidence_key": "evidence.json",
                "forecast_cutoff": "2026-01-01", "n_sims": 1}, "owner")
