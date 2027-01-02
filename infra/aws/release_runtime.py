"""Release a CI-built runtime without changing its production model configuration.

Only a successful main-branch CI job may use the dedicated AWS role. The existing
published alias is the rollback point. Failed candidate readiness never moves it.
"""
import argparse
import base64
import datetime as dt
import hashlib
import io
import json
import re
import subprocess
import time
import zipfile

CONFIG_FIELDS = (
    "Runtime", "Role", "Handler", "Timeout", "MemorySize", "VpcConfig",
    "Environment", "KMSKeyArn", "TracingConfig", "Layers", "FileSystemConfigs",
    "PackageType", "Architectures", "EphemeralStorage", "SnapStart",
    "LoggingConfig", "DeadLetterConfig", "ImageConfigResponse",
)

RELEASE_ENVIRONMENT_FIELDS = frozenset({
    "EXPANDED_RAG_BUCKET", "EXPANDED_RAG_PREFIX",
    "SPECIALIST_BUCKET", "SPECIALIST_PREFIX",
})


def ensure_current_main(revision):
    """Check immediately before publishing and again before moving prod."""
    result = subprocess.run(
        ["git", "ls-remote", "--exit-code", "origin", "refs/heads/main"],
        check=True, text=True, capture_output=True, timeout=30,
    )
    if result.stdout.split()[0] != revision:
        raise RuntimeError("Superseded release: origin/main has advanced")


def clean_config(configuration):
    # AWS VpcConfig may include system-generated VpcId, but both responses
    # come from the same API. Compare all deployment-relevant settings.
    return {field: configuration.get(field) for field in CONFIG_FIELDS}


def readiness(lambda_client, function, qualifier):
    event = {"httpMethod": "GET", "pathParameters": {"proxy": "readiness"}}
    result = lambda_client.invoke(FunctionName=function, Qualifier=qualifier,
                                  InvocationType="RequestResponse",
                                  Payload=json.dumps(event).encode())
    if result.get("FunctionError") or result.get("StatusCode") != 200:
        raise RuntimeError("Lambda readiness invocation failed")
    response = json.loads(result["Payload"].read())
    body = json.loads(response["body"])
    expected = {"male_T20", "female_T20", "male_ODI", "female_ODI"}
    available = body.get("model_artifacts", {})
    if (response["statusCode"] != 200 or set(available) != expected
            or not all(item.get("available") is True for item in available.values())):
        raise RuntimeError("Lambda readiness reports missing model artifacts")
    return result.get("ExecutedVersion")


def verify_artifact(s3, bucket, revision):
    if not re.fullmatch(r"[0-9a-f]{40}", revision):
        raise ValueError("Full Git SHA required")
    prefix = f"runtime/v1/{revision}/"
    provenance = json.loads(s3.get_object(Bucket=bucket, Key=prefix+"provenance.json")["Body"].read())
    if provenance.get("source_revision") != revision or provenance.get("artifact_key") != prefix+"function.zip":
        raise RuntimeError("Artifact provenance does not identify the exact release")
    obj = s3.get_object(Bucket=bucket, Key=provenance["artifact_key"])
    payload = obj["Body"].read()
    digest = hashlib.sha256(payload).hexdigest()
    if digest != provenance["artifact_sha256"]:
        raise RuntimeError("Artifact SHA256 mismatch")
    rag_prefix = None
    release_environment = {}
    with zipfile.ZipFile(io.BytesIO(payload)) as z:
        embedded = json.loads(z.read("source_revision.json"))
        if embedded.get("source_revision") != revision:
            raise RuntimeError("Packaged Git revision mismatch")
        release_environment = json.loads(z.read("release_environment.json"))
        if set(release_environment) != RELEASE_ENVIRONMENT_FIELDS or not all(
                isinstance(value, str) and value for value in release_environment.values()):
            raise RuntimeError("Invalid packaged worker/RAG release environment")
        if sum(item.file_size for item in z.infolist()) >= 262144000:
            raise RuntimeError("Lambda package exceeds uncompressed size limit")
        if "evidence_index_binding.json" in z.namelist():
            binding = json.loads(z.read("evidence_index_binding.json"))
            rag_prefix = binding.get("prefix", "")
            if (not re.fullmatch(r"rag/v1/bbl-players/[0-9a-f]{64}", rag_prefix)
                    or binding.get("document_count") != 540):
                raise RuntimeError("Invalid packaged RAG binding")
    version = obj.get("VersionId")
    if not version or version == "null":
        raise RuntimeError("Release artifacts must be versioned")
    return provenance["artifact_key"], version, digest, rag_prefix, release_environment


def verify_simulation_binding(s3, bucket, revision):
    response = s3.get_object(Bucket=bucket, Key=f"runtime/v1/{revision}/simulation-environment.json")
    binding = json.loads(response["Body"].read())
    expected_url = "https://sqs.ap-southeast-2.amazonaws.com/602322433189/disha-simulation-jobs.fifo"
    if (set(binding) != {"SIMULATION_QUEUE_URL", "SIMULATION_CODE_REVISION"}
            or binding["SIMULATION_QUEUE_URL"] != expected_url
            or binding["SIMULATION_CODE_REVISION"] != revision):
        raise RuntimeError("Invalid packaged simulation queue/revision binding")
    return binding


def evidence_readiness(lambda_client, function, qualifier, expected_prefix=None):
    """Verify the exact candidate executes the new RAG contract, not an older alias."""
    event = {"httpMethod":"POST", "pathParameters":{"proxy":"evidence/query"},
             "body":json.dumps({"question":"DP Hughes observed batting record", "player_id":"f3982af9", "limit":1, "include_source_history":True})}
    result = lambda_client.invoke(FunctionName=function, Qualifier=qualifier,
                                  InvocationType="RequestResponse", Payload=json.dumps(event).encode())
    if result.get("FunctionError") or result.get("StatusCode") != 200:
        raise RuntimeError("Lambda evidence invocation failed")
    response = json.loads(result["Payload"].read())
    body = json.loads(response["body"])
    if (response["statusCode"] != 200 or body.get("status") != "EVIDENCE_FOUND"
            or body.get("retrieval_backend") != "FAISS_INDEX_FLAT_IP_COSINE"
            or not body.get("documents") or body["documents"][0].get("player_id") != "f3982af9"
            or not body.get("citations") or body.get("llm_used") is not False):
        raise RuntimeError("Lambda evidence candidate failed factual/citation verification")
    if expected_prefix and not any(c.get("source_sha256") == expected_prefix.rsplit("/", 1)[-1]
                                   for c in body["citations"]):
        raise RuntimeError("Lambda evidence citation does not match accepted index source")
    history = body.get("source_history", {})
    players = history.get("players") or []
    if (history.get("status") != "CHECKSUM_BOUND_SOURCE_HISTORY"
            or history.get("source_manifest_sha256") != body["citations"][0].get("source_sha256")
            or not players or players[0].get("player_id") != "f3982af9"
            or not players[0].get("match_references")
            or not players[0]["match_references"][0].get("source_scorecard_sha256")):
        raise RuntimeError("Lambda evidence candidate did not return checksum-bound scorecard history")
    return result.get("ExecutedVersion")


def expanded_evidence_readiness(lambda_client, function, qualifier):
    """Verify a cohort-scoped expanded result before production receives traffic."""
    event = {"httpMethod": "POST", "pathParameters": {"proxy": "evidence/query"},
             "body": json.dumps({"question": "CA Vidler bowling workload",
                                 "player_id": "4332744d", "cohort": "all-t20-male", "limit": 1})}
    result = lambda_client.invoke(FunctionName=function, Qualifier=qualifier,
                                  InvocationType="RequestResponse", Payload=json.dumps(event).encode())
    if result.get("FunctionError") or result.get("StatusCode") != 200:
        raise RuntimeError("Lambda expanded evidence invocation failed")
    response = json.loads(result["Payload"].read())
    body = json.loads(response["body"])
    if (response["statusCode"] != 200 or body.get("status") != "EVIDENCE_FOUND"
            or body.get("embedding_model") != "sentence-transformers/all-MiniLM-L6-v2"
            or not body.get("documents") or not body.get("citations")
            or any(document.get("cohort") != "all-t20-male" for document in body["documents"])
            or body.get("llm_used") is not False):
        raise RuntimeError("Lambda expanded evidence candidate failed factual/citation verification")
    player = body["documents"][0]
    expected = {"player_id": "4332744d", "all_bowl_innings": 5, "all_legal_balls": 120,
                "bowl_innings": 4, "legal_balls": 96}
    if any(player.get(key) != value for key, value in expected.items()):
        raise RuntimeError("Lambda expanded evidence candidate returned stale Vidler workload")
    return result.get("ExecutedVersion")

def promote(lambda_client, function, previous, new_version, description, check_main, rag=None,
            expanded_rag=False):
    """Atomically route all traffic and roll back only our own failed release."""
    check_main()
    lambda_client.update_alias(FunctionName=function, Name="prod",
                               FunctionVersion=new_version, Description=description,
                               RevisionId=previous["RevisionId"],
                               RoutingConfig={"AdditionalVersionWeights": {}})
    try:
        # Control-plane alias readback can precede data-plane propagation.
        # Retry only the previous verified version; unexpected versions and
        # failed readiness still trigger the existing conditional rollback.
        for attempt in range(8):
            check_main()
            current = lambda_client.get_alias(FunctionName=function, Name="prod")
            if current["FunctionVersion"] != new_version or current.get("Description") != description:
                raise RuntimeError("Production alias readback mismatch")
            executed = readiness(lambda_client, function, "prod")
            if executed == new_version:
                if rag is not None and evidence_readiness(lambda_client, function, "prod", rag["prefix"]) != new_version:
                    raise RuntimeError("Production evidence invocation reached unexpected version")
                if expanded_rag and expanded_evidence_readiness(lambda_client, function, "prod") != new_version:
                    raise RuntimeError("Production expanded evidence invocation reached unexpected version")
                return current
            if executed != previous["FunctionVersion"] or attempt == 7:
                raise RuntimeError("Production invocation reached an unexpected version")
            time.sleep(min(attempt + 1, 3))
    except Exception:
        current = lambda_client.get_alias(FunctionName=function, Name="prod")
        if current["FunctionVersion"] == new_version and current.get("Description") == description:
            lambda_client.update_alias(
                FunctionName=function, Name="prod", FunctionVersion=previous["FunctionVersion"],
                Description=previous.get("Description", ""),
                RevisionId=current["RevisionId"],
                RoutingConfig=previous.get("RoutingConfig", {"AdditionalVersionWeights": {}}),
            )
            if lambda_client.get_alias(FunctionName=function, Name="prod")["FunctionVersion"] != previous["FunctionVersion"]:
                raise RuntimeError("Rollback verification failed")
        raise


def release(s3, lam, bucket, function, revision, check_main=None, rag=None, iam=None, require_packaged_rag=False):
    check_main = check_main or (lambda: ensure_current_main(revision))
    check_main()
    key, object_version, digest, packaged_rag, release_environment = verify_artifact(s3, bucket, revision)
    if require_packaged_rag and not packaged_rag:
        raise RuntimeError("Accepted runtime lacks packaged RAG binding")
    if packaged_rag and rag is not None and rag.get("prefix") != packaged_rag:
        raise RuntimeError("Requested RAG configuration conflicts with packaged RAG binding")
    evidence_binding = {"prefix": packaged_rag} if packaged_rag else rag
    code_sha = base64.b64encode(bytes.fromhex(digest)).decode()
    previous = lam.get_alias(FunctionName=function, Name="prod")
    production = lam.get_function_configuration(FunctionName=function, Qualifier=previous["FunctionVersion"])
    latest = lam.get_function_configuration(FunctionName=function)
    simulation = verify_simulation_binding(s3, bucket, revision)
    requested_environment = {**production.get("Environment", {}).get("Variables", {}), **release_environment, **simulation}
    requested_config = {**clean_config(production), "Environment": {"Variables": requested_environment}}
    if clean_config(latest) not in (clean_config(production), requested_config):
        raise RuntimeError("Unpublished Lambda configuration differs; refusing to promote unreviewed model config")
    if clean_config(latest) != requested_config:
        lam.update_function_configuration(FunctionName=function,
                                          Environment={"Variables": requested_environment},
                                          RevisionId=latest["RevisionId"])
        lam.get_waiter("function_updated_v2").wait(FunctionName=function)
        latest = lam.get_function_configuration(FunctionName=function)
        if clean_config(latest) != requested_config:
            raise RuntimeError("Packaged worker/RAG environment did not match Lambda readback")
    description = f"source={revision} artifact_sha256={digest} alias=prod"
    same_revision = previous.get("Description") == description and production["CodeSha256"] == code_sha
    if rag is not None:
        prefix = rag.get("prefix", "")
        if (not re.fullmatch(r"rag/v1/bbl-players/[0-9a-f]{64}", prefix)
                or prefix.rsplit("/", 1)[-1] != rag.get("expected_source_sha256")
                or rag.get("document_count") != 540 or iam is None):
            raise ValueError("Immutable source-bound RAG configuration and IAM client required")
        environment = dict(production.get("Environment", {}).get("Variables", {}))
        environment["FAISS_EVIDENCE_PREFIX"] = prefix
        requested_config = {**clean_config(production), "Environment": {"Variables": environment}}
        if same_revision and clean_config(production) != requested_config:
            raise RuntimeError("RAG configuration changed after initial artifact release; publish it in the same accepted release instead")
        if not same_revision:
            lam.update_function_configuration(FunctionName=function, Environment={"Variables": environment},
                                              RevisionId=latest["RevisionId"])
            lam.get_waiter("function_updated_v2").wait(FunctionName=function)
            latest = lam.get_function_configuration(FunctionName=function)
            if clean_config(latest) != requested_config:
                raise RuntimeError("RAG environment update changed unrelated runtime configuration")
        iam.put_role_policy(RoleName=production["Role"].rsplit("/", 1)[-1], PolicyName="EvidenceRag",
                            PolicyDocument=json.dumps({"Version":"2012-10-17", "Statement":[
                                {"Effect":"Allow", "Action":"bedrock:InvokeModel", "Resource":"arn:aws:bedrock:ap-southeast-2::foundation-model/amazon.titan-embed-text-v2:0"},
                                {"Effect":"Allow", "Action":"s3:GetObject", "Resource":[f"arn:aws:s3:::{bucket}/{prefix}/{name}" for name in ("manifest.json", "index.faiss", "documents.json")]},
                            ]}))
    expected_config = clean_config(latest)
    description = f"source={revision} artifact_sha256={digest} alias=prod"
    if previous.get("RoutingConfig", {}).get("AdditionalVersionWeights"):
        raise RuntimeError("Existing weighted production alias requires explicit review")
    if same_revision:
        if clean_config(production) != requested_config:
            raise RuntimeError("Packaged worker/RAG configuration changed after initial artifact release")
        new_version = previous["FunctionVersion"]
        if readiness(lam, function, "prod") != new_version:
            raise RuntimeError("Existing production invocation mismatch")
        if evidence_binding is not None and evidence_readiness(lam, function, new_version, evidence_binding["prefix"]) != new_version:
            raise RuntimeError("Existing production evidence verification mismatch")
        if expanded_evidence_readiness(lam, function, new_version) != new_version:
            raise RuntimeError("Existing production expanded evidence verification mismatch")
    else:
        check_main()
        updated = lam.update_function_code(FunctionName=function, S3Bucket=bucket, S3Key=key,
                                            S3ObjectVersion=object_version, RevisionId=latest["RevisionId"])
        if updated["CodeSha256"] != code_sha:
            raise RuntimeError("Uploaded package checksum mismatch")
        lam.get_waiter("function_updated_v2").wait(FunctionName=function)
        fresh = lam.get_function_configuration(FunctionName=function)
        if fresh["CodeSha256"] != code_sha or clean_config(fresh) != expected_config:
            raise RuntimeError("Lambda code/config changed before publication")
        new_version = lam.publish_version(FunctionName=function, CodeSha256=code_sha,
                                          RevisionId=fresh["RevisionId"], Description=description)["Version"]
        lam.get_waiter("function_active_v2").wait(FunctionName=function, Qualifier=new_version)
        published = lam.get_function_configuration(FunctionName=function, Qualifier=new_version)
        if published["CodeSha256"] != code_sha or clean_config(published) != expected_config:
            raise RuntimeError("Published code/config mismatch")
        if readiness(lam, function, new_version) != new_version:
            raise RuntimeError("Candidate invocation reached unexpected version")
        if evidence_binding is not None and evidence_readiness(lam, function, new_version, evidence_binding["prefix"]) != new_version:
            raise RuntimeError("Candidate evidence invocation reached unexpected version")
        if expanded_evidence_readiness(lam, function, new_version) != new_version:
            raise RuntimeError("Candidate expanded evidence invocation reached unexpected version")
        promote(lam, function, previous, new_version, description, check_main, rag=evidence_binding,
                expanded_rag=True)
    ledger = {
        "source_revision": revision, "artifact_key": key, "artifact_version_id": object_version,
        "artifact_sha256": digest, "lambda_code_sha256": code_sha,
        "lambda_version": new_version, "previous_alias_version": previous["FunctionVersion"],
        "alias": "prod", "verified_readiness": True, "model_configuration_changed": False,
        "worker_rag_environment_changed": clean_config(production) != requested_config,
        "worker_rag_environment": {**release_environment, **simulation},
        "rag_verified": evidence_binding is not None, "rag_artifact_prefix": evidence_binding.get("prefix") if evidence_binding else None,
        "expanded_rag_verified": True,
        "deployed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
    }
    ledger_key = f"runtime/v1/{revision}/automatic-deployment.json"
    s3.put_object(Bucket=bucket, Key=ledger_key, Body=json.dumps(ledger, indent=2).encode(),
                  ContentType="application/json")
    if json.loads(s3.get_object(Bucket=bucket, Key=ledger_key)["Body"].read()) != ledger:
        raise RuntimeError("Deployment ledger readback mismatch")
    return ledger


def main():
    import boto3
    parser = argparse.ArgumentParser()
    parser.add_argument("--function", required=True)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--region", default="ap-southeast-2")
    parser.add_argument("--rag-prefix", help="Optional immutable RAG artifact prefix; also verifies candidate query")
    parser.add_argument("--require-packaged-rag", action="store_true", help="Require the accepted runtime binding and verify live retrieval; no IAM/config mutation")
    args = parser.parse_args()
    rag = None
    if args.rag_prefix:
        source_sha = args.rag_prefix.rsplit("/", 1)[-1]
        rag = {"prefix": args.rag_prefix, "expected_source_sha256": source_sha, "document_count": 540}
    result = release(boto3.client("s3", region_name=args.region),
                     boto3.client("lambda", region_name=args.region),
                     args.bucket, args.function, args.revision,
                     rag=rag, iam=boto3.client("iam", region_name=args.region) if rag else None,
                     require_packaged_rag=args.require_packaged_rag)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
