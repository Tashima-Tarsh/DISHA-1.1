"""RAG release stays pinned, bounded and actually packaged."""
import json
from pathlib import Path

from scripts.smoke_public_workflow import call


ROOT=Path(__file__).resolve().parents[1]


def test_runtime_policy_is_scoped_to_approved_embedding_and_rag_prefix():
    template=json.loads((ROOT/"infra/aws/model-research-runtime.json").read_text())
    policy=next(p for p in template["Resources"]["Role"]["Properties"]["Policies"] if p["PolicyName"]=="EvidenceRag")
    statements=policy["PolicyDocument"]["Statement"]
    assert statements[0]=={"Effect":"Allow","Action":"bedrock:InvokeModel","Resource":"arn:aws:bedrock:ap-southeast-2::foundation-model/amazon.titan-embed-text-v2:0"}
    assert statements[1]["Action"]=="s3:GetObject"
    variables=template["Resources"]["Handler"]["Properties"]["Environment"]["Variables"]
    assert variables["FAISS_EVIDENCE_PREFIX"].startswith("rag/v1/bbl-players/")
    assert set(statements[1]["Resource"]) == {"arn:aws:s3:::disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/" + variables["FAISS_EVIDENCE_PREFIX"] + "/" + name for name in ("manifest.json", "index.faiss", "documents.json")}


def test_runtime_builder_includes_real_faiss_and_evidence_module():
    script=(ROOT/"infra/aws/build_runtime.sh").read_text()
    assert "faiss-cpu==1.9.0.post1" in (ROOT/"infra/aws/runtime-requirements.txt").read_text()
    assert "--platform manylinux2014_x86_64" in script
    assert "runtime-package" in (ROOT/".github/workflows/ci.yml").read_text()
    assert "from gl_engine.intelligence.faiss_rag import FaissEvidenceStore" in script


def test_release_coordinates_artifact_config_and_candidate_query():
    template=json.loads((ROOT/"infra/aws/model-research-runtime.json").read_text())
    artifact=template["Resources"]["Handler"]["Properties"]["Code"]
    assert artifact["S3Key"]=="runtime/v1/6054a5a73ddde6b657481d61f24995bbb6c34671/function.zip"
    # Main CI publishes the exact merge; config/IAM must be updated from the live
    # accepted artifact afterwards, never by rolling this template backwards.
    script=(ROOT/"infra/aws/release_runtime.py").read_text()
    assert "update_function_configuration" in script and "publish_version" in script
    assert "evidence_readiness" in script and "--rag-prefix" in script


def test_public_smoke_validates_rag_contract_from_real_lambda(monkeypatch):
    import scripts.smoke_public_workflow as smoke
    def fake_call(url,body=None,timeout=40):
        if url.endswith("/fixtures"):return 200,{"matches":[],"partial_outage":False}
        if url.endswith("/readiness?specialists=1"):
            return 200,{"status":"GRAND_LEAGUE_ENGINE_READY","model_artifacts":{
                key:{"available":True} for key in ("male_T20","female_T20","male_ODI","female_ODI")}}
        if url.endswith("/model-candidates"):
            return 200,{"models":[{"id":"fixture-candidate"}],"specialist_worker":{"worker_online":True,"cohorts":{
                key:{"status":"verified_bundle"} for key in ("t20-male","t20-female","odi-male","odi-female")}}}
        if url.endswith("/ownership/estimation-status"):return 200,{"actual_ownership_calibrated":False,"status":"HEURISTIC_UNCALIBRATED_NOT_ML_MODEL"}
        if url.endswith("/evidence/query"):
            assert body=={"question":"DP Hughes observed batting record","player_id":"f3982af9","limit":1,"include_source_history":True}
            return 200,{"status":"EVIDENCE_FOUND","retrieval_backend":"FAISS_INDEX_FLAT_IP_COSINE","documents":[{"text":"DP Hughes observed runs","player_id":"f3982af9","source_sha256":"a"*64}],"citations":[{"source_sha256":"a"*64}],"llm_used":False,
                        "source_history":{"status":"CHECKSUM_BOUND_SOURCE_HISTORY","source_manifest_sha256":"a"*64,
                                          "players":[{"player_id":"f3982af9","match_references":[{"source_scorecard_sha256":"b"*64}]}]}}
        raise AssertionError(url)
    monkeypatch.setattr(smoke,"call",fake_call)
    result=smoke.run_smoke("https://example.invalid",attempts=1)
    assert result["evidence_rag"]["status"]=="EVIDENCE_FOUND"
