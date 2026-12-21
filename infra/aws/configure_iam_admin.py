"""Switch existing DISHA-1.1 REST API methods to public/IAM access.

Run only after the requested revision is published on the prod alias. This
does not grant IAM permissions, delete Cognito resources or migrate records.
"""
import argparse
import json
import boto3

MODEL = "disha-cricket-model-runtime-Handler-2WZtavKLnTpb"
EXPECTED = {
    "history": {"/app/{proxy+}": {"GET": "NONE"}, "/{proxy+}": {"GET": "AWS_IAM"}},
    "model": {
        "/app/{proxy+}": {"GET": "NONE", "POST": "NONE"},
        "/app/matches": {"GET": "NONE"},
        "/app/deliveries": {"GET": "NONE"},
        "/app/fixtures": {"GET": "NONE"},
        "/private/{proxy+}": {"GET": "AWS_IAM", "POST": "AWS_IAM"},
        "/{proxy+}": {"GET": "AWS_IAM", "POST": "AWS_IAM"},
    },
}


def configure(region, history_api, model_api, revision, apply):
    gateway = boto3.client("apigateway", region_name=region)
    lam = boto3.client("lambda", region_name=region)
    alias = lam.get_alias(FunctionName=MODEL, Name="prod")
    if not alias.get("Description", "").startswith("source=" + revision + " "):
        raise RuntimeError("The exact IAM-capable revision must be deployed before cutover")
    result = []
    for api_kind, api in (("history", history_api), ("model", model_api)):
        resources = {x["path"]: x for page in gateway.get_paginator("get_resources").paginate(
            restApiId=api, embed=["methods"]
        ) for x in page["items"]}
        changes = []
        integration_changes = []
        for path, methods in EXPECTED[api_kind].items():
            resource = resources[path]
            for verb, auth in methods.items():
                current = resource["resourceMethods"][verb]
                if api_kind == "model" and path in ("/app/{proxy+}", "/private/{proxy+}", "/{proxy+}"):
                    uri = current["methodIntegration"]["uri"]
                    if not uri.endswith(":function:" + MODEL + ":prod/invocations"):
                        raise RuntimeError("Unexpected unpinned model integration")
                if api_kind == "model" and path == "/app/fixtures":
                    integration = current["methodIntegration"]
                    uri = integration["uri"]
                    pinned = ":function:" + MODEL + ":prod/invocations"
                    if integration["type"] != "AWS_PROXY":
                        raise RuntimeError("Unexpected fixture integration type")
                    if not uri.endswith(pinned):
                        legacy = ":function:disha-cricket-fixture-poller/invocations"
                        if not uri.endswith(legacy):
                            raise RuntimeError("Unknown fixture integration")
                        integration_changes.append((resource["id"], verb, uri.removesuffix(legacy) + pinned))
                if current["authorizationType"] != auth:
                    changes.append((resource["id"], verb, auth))
        if apply:
            for rid, verb, uri in integration_changes:
                gateway.update_integration(restApiId=api, resourceId=rid, httpMethod=verb,
                    patchOperations=[{"op": "replace", "path": "/uri", "value": uri}])
            for rid, verb, auth in changes:
                gateway.update_method(restApiId=api, resourceId=rid, httpMethod=verb,
                    patchOperations=[{"op":"replace","path":"/authorizationType","value":auth}])
            deployments = {}
            for stage in ("app-v1", "v1"):
                deployments[stage] = gateway.create_deployment(restApiId=api, stageName=stage,
                    description="Public cricket and IAM admin routes " + revision[:12])["id"]
            for stage in deployments:
                export = gateway.get_export(restApiId=api, stageName=stage, exportType="swagger",
                    parameters={"extensions":"integrations"}, accepts="application/json")
                document = json.loads(export["body"].read())
                for path, methods in EXPECTED[api_kind].items():
                    for verb, auth in methods.items():
                        security = document["paths"][path][verb.lower()].get("security", document.get("security", []))
                        wanted = [] if auth == "NONE" else [{"sigv4": []}]
                        if security != wanted:
                            raise RuntimeError("Stage authorization read-back mismatch")
            result.append({"api":api,"deployments":deployments,"changes":changes,"integration_changes":integration_changes})
        else:
            result.append({"api":api,"changes":changes,"integration_changes":integration_changes,"applied":False})
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--region", default="ap-southeast-2")
    parser.add_argument("--history-api", required=True)
    parser.add_argument("--model-api", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--apply", action="store_true")
    args=parser.parse_args()
    print(json.dumps(configure(args.region,args.history_api,args.model_api,args.revision,args.apply),indent=2))
