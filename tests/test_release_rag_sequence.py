"""Accepted code, config and candidate evidence are verified before prod promotion."""
import base64
import hashlib
import io
import json
import sys
import zipfile
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"infra/aws"))

import release_runtime


class Body:
    def __init__(self,payload):self.payload=payload
    def read(self):return self.payload


class FakeLambda:
    def __init__(self,artifact_bytes):
        self.artifact_bytes=artifact_bytes
        self.calls=[];self.env={"DATA_BUCKET":"bucket"};self.published=None;self.invocations=[]
        self.revision="revision-latest";self.alias=None;self.published_env=None
    def get_alias(self,**kwargs):
        return self.alias or {"FunctionVersion":"89","Description":"source=old artifact_sha256=old","RevisionId":"alias-revision"}
    def update_function_code(self,**kwargs):
        self.calls.append(("code",kwargs))
        return {"CodeSha256":base64.b64encode(hashlib.sha256(self.artifact_bytes).digest()).decode()}
    def get_function_configuration(self,**kwargs):
        if kwargs.get("Qualifier") in ("89","90"):
            return {"CodeSha256":base64.b64encode(hashlib.sha256(self.artifact_bytes).digest()).decode(),
                    "Environment":{"Variables":self.env},"Role":"arn:aws:iam::1:role/test"}
        return {"CodeSha256":base64.b64encode(hashlib.sha256(self.artifact_bytes).digest()).decode(),
                "Environment":{"Variables":self.published_env or self.env},"Role":"arn:aws:iam::1:role/test","RevisionId":self.revision}
    def update_function_configuration(self,**kwargs):
        self.calls.append(("configure",kwargs));self.env=kwargs["Environment"]["Variables"]
    def get_published_configuration(self,**kwargs):
        return {"CodeSha256":base64.b64encode(hashlib.sha256(self.artifact_bytes).digest()).decode(),
                "Environment":{"Variables":self.env},"Role":"arn:aws:iam::1:role/test"}
    def publish_version(self,**kwargs):
        self.calls.append(("publish",kwargs));self.published="90";self.published_env=self.env;return {"Version":"90"}
    def get_waiter(self,name):
        class W:
            def wait(self,**kwargs):pass
        return W()
    def invoke(self,**kwargs):
        self.invocations.append(kwargs)
        body={"model_artifacts":{key:{"available":True} for key in ("male_T20","female_T20","male_ODI","female_ODI")}}
        event=json.loads(kwargs["Payload"])
        if event.get("body") and "cohort" in json.loads(event["body"]):
            request = json.loads(event["body"])
            assert request["player_id"] == "4332744d"
            body={"status":"EVIDENCE_FOUND","embedding_model":"sentence-transformers/all-MiniLM-L6-v2",
                  "documents":[{"cohort":"all-t20-male","player_id":"4332744d",
                                "all_bowl_innings":5,"all_legal_balls":120,
                                "bowl_innings":4,"legal_balls":96}],
                  "citations":[{"key":"observed"}],"llm_used":False}
        elif event["httpMethod"]=="POST":
            body={"status":"EVIDENCE_FOUND","retrieval_backend":"FAISS_INDEX_FLAT_IP_COSINE",
                  "documents":[{"player_id":"f3982af9"}],"citations":[{"source_sha256":self.env.get("FAISS_EVIDENCE_PREFIX", "a"*64).rsplit("/", 1)[-1]}],"llm_used":False}
            body["source_history"]={"status":"CHECKSUM_BOUND_SOURCE_HISTORY",
                                    "source_manifest_sha256":body["citations"][0]["source_sha256"],
                                    "players":[{"player_id":"f3982af9","match_references":[{"source_scorecard_sha256":"b"*64}]}]}
        return {"StatusCode":200,"ExecutedVersion":self.alias["FunctionVersion"] if kwargs.get("Qualifier")=="prod" else kwargs.get("Qualifier","$LATEST"),
                "Payload":Body(json.dumps({"statusCode":200,"body":json.dumps(body)}).encode())}
    def update_alias(self,**kwargs):
        self.calls.append(("alias",kwargs))
        if "rollback" not in kwargs.get("Description",""):self.published_env=self.env;self.alias={"FunctionVersion":kwargs["FunctionVersion"],"Description":kwargs["Description"],"RevisionId":"alias-new"}


class S3:
    def __init__(self, binding=None):
        self.artifact=io.BytesIO()
        with zipfile.ZipFile(self.artifact,"w") as z:
            z.writestr("source_revision.json",json.dumps({"source_revision":"a"*40}))
            z.writestr("release_environment.json",json.dumps({
                "EXPANDED_RAG_BUCKET":"bucket","EXPANDED_RAG_PREFIX":"rag-query/",
                "SPECIALIST_BUCKET":"models","SPECIALIST_PREFIX":"candidate/"}))
            if binding is not None:
                z.writestr("evidence_index_binding.json", json.dumps(binding))
        self.raw=self.artifact.getvalue();self.digest=hashlib.sha256(self.raw).hexdigest()
    def get_object(self,*,Bucket,Key):
        if Key.endswith("provenance.json"):
            return {"Body":Body(json.dumps({"source_revision":"a"*40,"artifact_key":f"runtime/v1/{'a'*40}/function.zip","artifact_sha256":self.digest}).encode())}
        if Key.endswith("automatic-deployment.json"):
            return {"Body":Body(self.saved["Body"])}
        if Key.endswith("simulation-environment.json"):
            return {"Body":Body(json.dumps({"SIMULATION_QUEUE_URL":"https://sqs.ap-southeast-2.amazonaws.com/602322433189/disha-simulation-jobs.fifo", "SIMULATION_CODE_REVISION":"a"*40}).encode())}
        return {"Body":Body(self.raw),"VersionId":"artifact-version"}
    def put_object(self,**kwargs):self.saved=kwargs


def test_rag_release_publishes_configured_version_and_checks_candidate_before_alias():
    store=S3();lam=FakeLambda(store.raw);iam=type("IAM",(),{"put_role_policy":lambda self,**kwargs:None})()
    result=release_runtime.release(store,lam,"bucket","function","a"*40,check_main=lambda:None,
                                   rag={"prefix":"rag/v1/bbl-players/"+"b"*64,"expected_source_sha256":"b"*64,"document_count":540},iam=iam)
    assert [x[0] for x in lam.calls]==["configure","configure","code","publish","alias"]
    assert lam.env["FAISS_EVIDENCE_PREFIX"].endswith("b"*64)
    assert any(x.get("Qualifier")=="90" and json.loads(x["Payload"])["httpMethod"]=="POST" for x in lam.invocations)
    assert result["lambda_version"]=="90" and result["rag_verified"] is True


def test_rag_release_rejects_candidate_query_failure_without_alias_switch():
    store=S3();lam=FakeLambda(store.raw)
    original=lam.invoke
    def fail(**kwargs):
        if json.loads(kwargs["Payload"])["httpMethod"]=="POST":
            raise RuntimeError("evidence query failed")
        return original(**kwargs)
    lam.invoke=fail
    with pytest.raises(RuntimeError,match="evidence query failed"):
        release_runtime.release(store,lam,"bucket","function","a"*40,check_main=lambda:None,
                                rag={"prefix":"rag/v1/bbl-players/"+"b"*64,"expected_source_sha256":"b"*64,"document_count":540},iam=type("IAM",(),{"put_role_policy":lambda self,**kwargs:None})())
    assert not any(x[0]=="alias" for x in lam.calls)


def test_same_revision_with_new_rag_config_still_publishes_and_verifies_candidate():
    store=S3();lam=FakeLambda(store.raw)
    description=f"source={'a'*40} artifact_sha256={store.digest} alias=prod"
    lam.alias={"FunctionVersion":"89","Description":description,"RevisionId":"alias-revision"}
    lam.env.update({"EXPANDED_RAG_BUCKET":"bucket","EXPANDED_RAG_PREFIX":"rag-query/",
                    "SPECIALIST_BUCKET":"models","SPECIALIST_PREFIX":"candidate/",
                    "SIMULATION_QUEUE_URL":"https://sqs.ap-southeast-2.amazonaws.com/602322433189/disha-simulation-jobs.fifo",
                    "SIMULATION_CODE_REVISION":"a"*40})
    with pytest.raises(RuntimeError,match="configuration changed after initial artifact release"):
        release_runtime.release(store,lam,"bucket","function","a"*40,check_main=lambda:None,
                                rag={"prefix":"rag/v1/bbl-players/"+"b"*64,"expected_source_sha256":"b"*64,"document_count":540},iam=type("IAM",(),{"put_role_policy":lambda self,**kwargs:None})())
    assert not any(x[0]=="configure" for x in lam.calls)


def test_same_revision_with_matching_rag_config_verifies_without_republishing():
    store=S3();lam=FakeLambda(store.raw)
    lam.env["FAISS_EVIDENCE_PREFIX"]="rag/v1/bbl-players/"+"b"*64
    description=f"source={'a'*40} artifact_sha256={store.digest} alias=prod"
    lam.alias={"FunctionVersion":"89","Description":description,"RevisionId":"alias-revision"}
    result=release_runtime.release(store,lam,"bucket","function","a"*40,check_main=lambda:None,
                                   rag={"prefix":"rag/v1/bbl-players/"+"b"*64,"expected_source_sha256":"b"*64,"document_count":540},iam=type("IAM",(),{"put_role_policy":lambda self,**kwargs:None})())
    assert result["lambda_version"]=="89" and result["rag_verified"] is True
    assert not any(x[0]=="publish" for x in lam.calls)
    assert any(x.get("Qualifier")=="89" and json.loads(x["Payload"])["httpMethod"]=="POST" for x in lam.invocations)


def test_packaged_worker_environment_is_published_without_changing_incumbents():
    store=S3();lam=FakeLambda(store.raw)
    result=release_runtime.release(store,lam,"bucket","function","a"*40,check_main=lambda:None)
    assert lam.env["DATA_BUCKET"]=="bucket"
    assert lam.env["SPECIALIST_PREFIX"]=="candidate/"
    assert lam.env["EXPANDED_RAG_BUCKET"]=="bucket"
    assert result["model_configuration_changed"] is False
    assert result["worker_rag_environment_changed"] is True
    assert result["expanded_rag_verified"] is True


def test_expanded_evidence_failure_keeps_incumbent_alias():
    store=S3();lam=FakeLambda(store.raw)
    original=lam.invoke
    def fail(**kwargs):
        event=json.loads(kwargs["Payload"])
        if event.get("body") and "cohort" in json.loads(event["body"]):
            raise RuntimeError("expanded worker unavailable")
        return original(**kwargs)
    lam.invoke=fail
    with pytest.raises(RuntimeError,match="expanded worker unavailable"):
        release_runtime.release(store,lam,"bucket","function","a"*40,check_main=lambda:None)
    assert lam.alias is None
    assert not any(x[0]=="alias" for x in lam.calls)


def test_code_only_release_verifies_packaged_rag_before_and_after_promotion():
    prefix = "rag/v1/bbl-players/" + "a" * 64
    store = S3({"prefix": prefix, "document_count": 540})
    lam = FakeLambda(store.raw)
    result = release_runtime.release(store, lam, "bucket", "function", "a" * 40,
                                     check_main=lambda: None, require_packaged_rag=True)
    assert [x[0] for x in lam.calls] == ["configure", "code", "publish", "alias"]
    assert "FAISS_EVIDENCE_PREFIX" not in lam.env
    assert result["rag_verified"] is True and result["rag_artifact_prefix"] == prefix
    evidence_calls = [c["Qualifier"] for c in lam.invocations if json.loads(c["Payload"])["httpMethod"] == "POST"]
    assert evidence_calls == ["90", "90", "prod", "prod"]
    incumbent_calls = [c for c in lam.invocations if json.loads(c["Payload"])["httpMethod"] == "POST"
                       and json.loads(json.loads(c["Payload"])["body"]).get("player_id") == "f3982af9"]
    assert len(incumbent_calls) == 2
    assert all(json.loads(json.loads(c["Payload"])["body"])["player_id"] == "f3982af9" for c in incumbent_calls)


def test_code_only_release_rejects_missing_packaged_binding_before_mutation():
    store = S3(); lam = FakeLambda(store.raw)
    with pytest.raises(RuntimeError, match="RAG binding"):
        release_runtime.release(store, lam, "bucket", "function", "a" * 40,
                                check_main=lambda: None, require_packaged_rag=True)
    assert lam.calls == []


def test_code_only_release_rejects_failing_evidence_before_alias_switch():
    store = S3({"prefix": "rag/v1/bbl-players/" + "a" * 64, "document_count": 540})
    lam = FakeLambda(store.raw)
    original = lam.invoke
    def fail(**kwargs):
        if json.loads(kwargs["Payload"])["httpMethod"] == "POST":
            raise RuntimeError("evidence query failed")
        return original(**kwargs)
    lam.invoke = fail
    with pytest.raises(RuntimeError, match="evidence query failed"):
        release_runtime.release(store, lam, "bucket", "function", "a" * 40,
                                check_main=lambda: None, require_packaged_rag=True)
    assert not any(x[0] == "alias" for x in lam.calls)
