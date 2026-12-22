"""Atomically deploy a checksum-verified runtime artifact to a Lambda alias.

Usage:
  python infra/aws/deploy_runtime.py --function-name NAME --source-revision SHA \
    --provenance-key runtime/v1/SHA/provenance.json --alias prod --api-id API_ID
"""
import argparse
import base64
import datetime
import hashlib
import json
import re
from pathlib import Path

import boto3
from botocore.exceptions import ClientError


def ensure_runtime_read_policy(iam, role_arn, policy_path):
    account = role_arn.split(":")[4]
    role_name = role_arn.split("/")[-1]
    policy_arn = f"arn:aws:iam::{account}:policy/disha-cricket-runtime-read-managed"
    document = Path(policy_path).read_text()
    try:
        existing = iam.get_policy(PolicyArn=policy_arn)["Policy"]
        current = iam.get_policy_version(PolicyArn=policy_arn,
            VersionId=existing["DefaultVersionId"])["PolicyVersion"]["Document"]
        if isinstance(current, str):
            current = json.loads(current)
        # IAM retains at most five policy versions. Reusing an identical policy
        # avoids exhausting that limit on repeated deployments.
        if current != json.loads(document):
            iam.create_policy_version(PolicyArn=policy_arn, PolicyDocument=document,
                                      SetAsDefault=True)
    except iam.exceptions.NoSuchEntityException:
        iam.create_policy(PolicyName="disha-cricket-runtime-read-managed",
                          PolicyDocument=document)
    iam.attach_role_policy(RoleName=role_name, PolicyArn=policy_arn)
    return policy_arn


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--function-name", required=True)
    parser.add_argument("--source-revision", required=True)
    parser.add_argument("--provenance-key", required=True)
    parser.add_argument("--alias", default="prod")
    parser.add_argument("--api-id")
    parser.add_argument("--stage", default="app-v1")
    parser.add_argument("--bucket", default="disha-cricket-evidence-foundation-archive-wcey2ak5ftu1")
    parser.add_argument("--region", default="ap-southeast-2")
    parser.add_argument("--runtime-read-policy",
                        default=str(Path(__file__).with_name("runtime-read-policy.json")))
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{40}", args.source_revision):
        raise ValueError("Full Git source revision required")
    s3 = boto3.client("s3", region_name=args.region)
    lam = boto3.client("lambda", region_name=args.region)
    provenance = json.loads(s3.get_object(Bucket=args.bucket, Key=args.provenance_key)["Body"].read())
    if provenance.get("source_revision") != args.source_revision:
        raise ValueError("Provenance source revision mismatch")
    artifact_key = provenance["artifact_key"]
    artifact_response = s3.get_object(Bucket=args.bucket, Key=artifact_key)
    artifact = artifact_response["Body"].read()
    artifact_version = artifact_response.get("VersionId")
    digest = hashlib.sha256(artifact).hexdigest()
    if digest != provenance["artifact_sha256"]:
        raise ValueError("Artifact checksum mismatch")
    expected_code_sha = base64.b64encode(bytes.fromhex(digest)).decode()
    description = f"source={args.source_revision} artifact_sha256={digest} alias={args.alias}"
    latest = lam.get_function_configuration(FunctionName=args.function_name)
    try:
        previous_alias = lam.get_alias(FunctionName=args.function_name, Name=args.alias)
    except lam.exceptions.ResourceNotFoundException:
        previous_alias = None
    upload = {"FunctionName": args.function_name, "S3Bucket": args.bucket,
              "S3Key": artifact_key, "RevisionId": latest["RevisionId"]}
    if artifact_version:
        upload["S3ObjectVersion"] = artifact_version
    updated = lam.update_function_code(**upload)
    if updated["CodeSha256"] != expected_code_sha:
        raise RuntimeError("Updated Lambda code checksum mismatch; alias not switched")
    lam.get_waiter("function_updated").wait(FunctionName=args.function_name)
    version = lam.publish_version(FunctionName=args.function_name, Description=description,
        CodeSha256=expected_code_sha, RevisionId=updated["RevisionId"])["Version"]
    lam.get_waiter("function_updated").wait(FunctionName=args.function_name)
    configuration = lam.get_function_configuration(FunctionName=args.function_name, Qualifier=version)
    if configuration["CodeSha256"] != expected_code_sha:
        raise RuntimeError("Published Lambda code checksum mismatch")
    iam = boto3.client("iam")
    read_policy_arn = ensure_runtime_read_policy(iam, configuration["Role"], args.runtime_read_policy)
    alias_arn = f"arn:aws:lambda:{args.region}:{configuration['FunctionArn'].split(':')[4]}:{args.function_name}:{args.alias}"
    if previous_alias is None:
        lam.create_alias(FunctionName=args.function_name, Name=args.alias,
                         FunctionVersion=version, Description=description)
    else:
        lam.update_alias(FunctionName=args.function_name, Name=args.alias,
                         FunctionVersion=version, Description=description,
                         RevisionId=previous_alias["RevisionId"])
    account = configuration["FunctionArn"].split(":")[4]
    deployment_id = None
    if args.api_id:
        statement_id = f"apigateway-{args.api_id}-{args.alias}"
        try:
            lam.add_permission(FunctionName=f"{args.function_name}:{args.alias}",
                               StatementId=statement_id, Action="lambda:InvokeFunction",
                               Principal="apigateway.amazonaws.com",
                               SourceArn=f"arn:aws:execute-api:{args.region}:{account}:{args.api_id}/*")
        except ClientError as exc:
            if exc.response["Error"]["Code"] != "ResourceConflictException":
                raise
        api = boto3.client("apigateway", region_name=args.region)
        resources = api.get_resources(restApiId=args.api_id, limit=500)["items"]
        pattern = re.compile(r":function:" + re.escape(args.function_name) + r"(?::[^/]+)?/invocations")
        replacement = f":function:{args.function_name}:{args.alias}/invocations"
        updated = 0
        for resource in resources:
            for method in resource.get("resourceMethods", {}):
                integration = api.get_integration(restApiId=args.api_id, resourceId=resource["id"], httpMethod=method)
                uri = integration.get("uri", "")
                if pattern.search(uri):
                    api.update_integration(restApiId=args.api_id, resourceId=resource["id"],
                        httpMethod=method, patchOperations=[{"op": "replace", "path": "/uri", "value": pattern.sub(replacement, uri)}])
                    updated += 1
        if not updated:
            raise RuntimeError("No API Gateway Lambda integration found for function")
        deployment = api.create_deployment(restApiId=args.api_id,
            description=f"source={args.source_revision} artifact_sha256={digest} alias={args.alias}")
        deployment_id = deployment["id"]
        api.update_stage(restApiId=args.api_id, stageName=args.stage,
            patchOperations=[{"op": "replace", "path": "/deploymentId", "value": deployment_id}])
    ledger = {
        "source_revision": args.source_revision, "artifact_key": artifact_key,
        "artifact_sha256": digest, "lambda_version": version,
        "lambda_code_sha256": configuration["CodeSha256"], "alias": args.alias,
        "artifact_version_id": artifact_version,
        "previous_alias_version": previous_alias["FunctionVersion"] if previous_alias else None,
        "alias_arn": alias_arn, "api_id": args.api_id,
        "runtime_read_policy_arn": read_policy_arn,
        "api_stage": args.stage, "api_deployment_id": deployment_id,
        "deployed_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
    }
    s3.put_object(Bucket=args.bucket, Key=f"runtime/v1/{args.source_revision}/deployment.json",
                  Body=json.dumps(ledger, indent=2).encode(), ContentType="application/json")
    print(json.dumps(ledger, indent=2))


if __name__ == "__main__":
    main()
