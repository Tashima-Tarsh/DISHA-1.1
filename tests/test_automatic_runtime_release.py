import hashlib
import io
import json
import zipfile
from unittest.mock import Mock, patch

import pytest

from infra.aws import release_runtime as release


def body(value):
    return io.BytesIO(json.dumps(value).encode())


def readiness_result(version="65", available=True):
    models = {key: {"available": available} for key in
              ("male_T20", "female_T20", "male_ODI", "female_ODI")}
    return {"StatusCode": 200, "ExecutedVersion": version,
            "Payload": body({"statusCode": 200, "body": json.dumps({"model_artifacts": models})})}


def test_readiness_checks_all_four_cohorts():
    lam = Mock()
    lam.invoke.return_value = readiness_result()
    assert release.readiness(lam, "function", "65") == "65"
    lam.invoke.return_value = readiness_result(available=False)
    with pytest.raises(RuntimeError, match="missing model"):
        release.readiness(lam, "function", "65")


def test_release_uses_verified_immutable_artifact():
    revision = "a" * 40
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as z:
        z.writestr("source_revision.json", json.dumps({"source_revision": revision}))
        z.writestr("release_environment.json", json.dumps({
            "EXPANDED_RAG_BUCKET": "bucket", "EXPANDED_RAG_PREFIX": "rag-query/",
            "SPECIALIST_BUCKET": "models", "SPECIALIST_PREFIX": "candidate/",
        }))
    payload = buffer.getvalue()
    key = f"runtime/v1/{revision}/function.zip"
    provenance = {"source_revision": revision, "artifact_key": key,
                  "artifact_sha256": hashlib.sha256(payload).hexdigest()}
    s3 = Mock()
    s3.get_object.side_effect = [{"Body": body(provenance)},
                                 {"Body": io.BytesIO(payload), "VersionId": "immutable"}]
    worker_environment = {
        "EXPANDED_RAG_BUCKET": "bucket", "EXPANDED_RAG_PREFIX": "rag-query/",
        "SPECIALIST_BUCKET": "models", "SPECIALIST_PREFIX": "candidate/",
    }
    assert release.verify_artifact(s3, "bucket", revision) == (
        key, "immutable", provenance["artifact_sha256"], None, worker_environment)
    s3.get_object.side_effect = [{"Body": body(provenance)},
                                 {"Body": io.BytesIO(payload + b"tamper"), "VersionId": "immutable"}]
    with pytest.raises(RuntimeError, match="checksum|SHA256"):
        release.verify_artifact(s3, "bucket", revision)


def test_packaged_expanded_bridge_preserves_verified_evidence_run():
    script = open("infra/aws/build_runtime.sh").read()
    prefix = "gl_research/runs/evidence/evidence-42f2873-v1/rag-query/"
    assert f'"EXPANDED_RAG_PREFIX": "{prefix}"' in script
    assert '"EXPANDED_RAG_PREFIX": "gl_research/runs/retraining/' not in script
    assert f'os.environ.get("EXPANDED_RAG_PREFIX", "{prefix}")' in open("gl_engine/intelligence/expanded_rag_runtime.py").read()
    template = json.load(open("infra/aws/model-research-runtime.json"))
    policies = template["Resources"]["Role"]["Properties"]["Policies"]
    bridge = next(policy for policy in policies if policy["PolicyName"] == "ExpandedRagQueryBridge")
    resources = bridge["PolicyDocument"]["Statement"][0]["Resource"]
    assert resources == [f"arn:aws:s3:::disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/{prefix}*"]
    assert bridge["PolicyDocument"]["Statement"][0]["Action"] == ["s3:GetObject", "s3:PutObject"]


def test_expanded_evidence_rejects_stale_vidler_workload():
    lam = Mock()
    body_value = {"status": "EVIDENCE_FOUND", "embedding_model": "sentence-transformers/all-MiniLM-L6-v2",
                  "documents": [{"cohort": "all-t20-male", "player_id": "4332744d",
                                 "all_bowl_innings": 4, "all_legal_balls": 96,
                                 "bowl_innings": 4, "legal_balls": 96}],
                  "citations": [{"key": "observed"}], "llm_used": False}
    lam.invoke.return_value = {"StatusCode": 200, "ExecutedVersion": "65",
                               "Payload": body({"statusCode": 200, "body": json.dumps(body_value)})}
    with pytest.raises(RuntimeError, match="stale Vidler workload"):
        release.expanded_evidence_readiness(lam, "function", "65")


def test_simulation_binding_requires_exact_queue_and_revision():
    revision = "a" * 40
    binding = {"SIMULATION_QUEUE_URL": "https://sqs.ap-southeast-2.amazonaws.com/602322433189/disha-simulation-jobs.fifo",
               "SIMULATION_CODE_REVISION": revision}
    s3 = Mock()
    s3.get_object.return_value = {"Body": body(binding)}
    assert release.verify_simulation_binding(s3, "bucket", revision) == binding
    s3.get_object.return_value = {"Body": body({**binding, "SIMULATION_CODE_REVISION": "b" * 40})}
    with pytest.raises(RuntimeError, match="simulation queue/revision"):
        release.verify_simulation_binding(s3, "bucket", revision)


def test_model_config_drift_never_updates_code():
    s3, lam = Mock(), Mock()
    lam.get_alias.return_value = {"FunctionVersion": "64", "RevisionId": "old"}
    lam.get_function_configuration.side_effect = [
        {"Environment": {"Variables": {"MODEL_INVENTORY_KEY": "active"}}},
        {"Environment": {"Variables": {"MODEL_INVENTORY_KEY": "unreviewed"}}},
    ]
    with patch.object(release, "verify_artifact", return_value=("key", "V", "a"*64, None, {})), patch.object(release, "verify_simulation_binding", return_value={}):
        with pytest.raises(RuntimeError, match="configuration differs"):
            release.release(s3, lam, "bucket", "function", "a"*40, check_main=lambda: None)
    lam.update_function_code.assert_not_called()
    lam.update_alias.assert_not_called()


def test_superseded_release_never_moves_alias():
    lam = Mock()
    previous = {"FunctionVersion": "64", "RevisionId": "old"}
    check_main = Mock(side_effect=RuntimeError("Superseded"))
    with pytest.raises(RuntimeError, match="Superseded"):
        release.promote(lam, "function", previous, "65", "new", check_main)
    lam.update_alias.assert_not_called()


def test_post_switch_failure_rolls_back_our_version():
    lam = Mock()
    previous = {"FunctionVersion": "64", "RevisionId": "old", "Description": "old",
                "RoutingConfig": {"AdditionalVersionWeights": {}}}
    current = {"FunctionVersion": "65", "RevisionId": "new", "Description": "new"}
    lam.get_alias.side_effect = [current, current, previous]
    lam.invoke.return_value = readiness_result(available=False)
    with pytest.raises(RuntimeError, match="missing model"):
        release.promote(lam, "function", previous, "65", "new", lambda: None)
    assert lam.update_alias.call_count == 2
    assert lam.update_alias.call_args.kwargs["FunctionVersion"] == "64"
    assert lam.update_alias.call_args.kwargs["RevisionId"] == "new"


def test_successful_promotion_checks_actual_executed_version():
    lam = Mock()
    previous = {"FunctionVersion": "64", "RevisionId": "old"}
    current = {"FunctionVersion": "65", "RevisionId": "new", "Description": "new"}
    lam.get_alias.return_value = current
    lam.invoke.return_value = readiness_result()
    assert release.promote(lam, "function", previous, "65", "new", lambda: None) == current
    assert lam.update_alias.call_count == 1


def test_alias_propagation_retries_only_previous_version():
    lam = Mock()
    previous = {"FunctionVersion": "64", "RevisionId": "old"}
    current = {"FunctionVersion": "65", "RevisionId": "new", "Description": "new"}
    lam.get_alias.return_value = current
    lam.invoke.side_effect = [readiness_result("64"), readiness_result("64"), readiness_result("65")]
    with patch.object(release.time, "sleep") as sleep:
        assert release.promote(lam, "function", previous, "65", "new", lambda: None) == current
    assert sleep.call_count == 2
    assert lam.update_alias.call_count == 1


def test_alias_propagation_rejects_unrelated_version():
    lam = Mock()
    previous = {"FunctionVersion": "64", "RevisionId": "old", "Description": "old"}
    current = {"FunctionVersion": "65", "RevisionId": "new", "Description": "new"}
    lam.get_alias.side_effect = [current, current, previous]
    lam.invoke.return_value = readiness_result("63")
    with patch.object(release.time, "sleep") as sleep:
        with pytest.raises(RuntimeError, match="unexpected version"):
            release.promote(lam, "function", previous, "65", "new", lambda: None)
    sleep.assert_not_called()
    assert lam.update_alias.call_count == 2
