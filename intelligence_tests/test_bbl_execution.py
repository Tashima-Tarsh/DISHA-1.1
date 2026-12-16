from datetime import date

import pytest

from gl_engine.intelligence.bbl_execution import execute_historical
from gl_engine.intelligence.delivery import load_model
from gl_engine.intelligence.evidence import HistoricalEvidence


def test_post_cutoff_model_is_rejected_before_historical_simulation():
    import boto3
    try:
        s3 = boto3.client("s3")
        s3.head_object(Bucket="disha-cricket-evidence-foundation-archive-wcey2ak5ftu1",
                       Key="gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v2/evidence.json")
        model = load_model("/home/sagemaker-user/DISHA-1.1/var/male-model.json")
        evidence = HistoricalEvidence(__import__("json").load(open("/home/sagemaker-user/DISHA-1.1/var/male-evidence.json")))
    except Exception:
        pytest.skip("Pinned model/evidence unavailable")
    with pytest.raises(ValueError, match="chronology is not cutoff-safe"):
        execute_historical(s3, bucket="disha-cricket-evidence-foundation-archive-wcey2ak5ftu1",
            evidence_key="gl_research/bbl/cricsheet/7f3754ce9d82f94d/derived-v2/evidence.json",
            match_id="1324624", model=model, identity_evidence=evidence, before=date(2022, 12, 13), n_sims=2)


def test_fixture_date_must_match_information_cutoff():
    with pytest.raises(TypeError, match="date"):
        execute_historical(None, bucket="x", evidence_key="x", match_id="1324624", model=None,
                           identity_evidence=None, before="2022-12-13")
