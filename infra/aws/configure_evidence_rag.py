"""Bind an already accepted Lambda revision to its immutable RAG artifact.

Never moves prod, resets $LATEST code, changes model prefixes or deploys the
stale CloudFormation Code reference. Existing separately managed policies remain.
"""
import argparse
import json
import re

import boto3

from release_runtime import clean_config

FUNCTION="disha-cricket-model-runtime-Handler-2WZtavKLnTpb"
BUCKET="disha-cricket-evidence-foundation-archive-wcey2ak5ftu1"
POLICY={"Version":"2012-10-17","Statement":[
    {"Effect":"Allow","Action":"bedrock:InvokeModel","Resource":"arn:aws:bedrock:ap-southeast-2::foundation-model/amazon.titan-embed-text-v2:0"},
    {"Effect":"Allow","Action":"s3:GetObject","Resource":f"arn:aws:s3:::{BUCKET}/rag/v1/*"},
]}


def configure(lambda_client,iam_client,*,expected_revision,prefix):
    if not re.fullmatch(r"[0-9a-f]{40}",expected_revision):
        raise ValueError("Accepted source revision required")
    if not re.fullmatch(r"rag/v1/bbl-players/[0-9a-f]{64}",prefix):
        raise ValueError("Immutable RAG artifact prefix required")
    alias=lambda_client.get_alias(FunctionName=FUNCTION,Name="prod")
    if not alias.get("Description","").startswith("source="+expected_revision+" "):
        raise RuntimeError("Accepted Lambda revision is not the current prod alias")
    published=lambda_client.get_function_configuration(FunctionName=FUNCTION,Qualifier=alias["FunctionVersion"])
    latest=lambda_client.get_function_configuration(FunctionName=FUNCTION)
    if clean_config(latest)!=clean_config(published):
        raise RuntimeError("Unpublished Lambda configuration drift; refusing to overwrite it")
    environment=dict(published.get("Environment",{}).get("Variables",{}))
    environment["FAISS_EVIDENCE_PREFIX"]=prefix
    role=published["Role"].rsplit("/",1)[-1]
    before={"alias_version":alias["FunctionVersion"],"expected_revision":expected_revision,"prefix":prefix,
            "role":role,"environment_change":{"FAISS_EVIDENCE_PREFIX":prefix}}
    lambda_client.update_function_configuration(FunctionName=FUNCTION,Environment={"Variables":environment},
                                                RevisionId=latest["RevisionId"])
    lambda_client.get_waiter("function_updated_v2").wait(FunctionName=FUNCTION)
    iam_client.put_role_policy(RoleName=role,PolicyName="EvidenceRag",PolicyDocument=json.dumps(POLICY))
    return before


def readiness(lambda_client,event):
    result=lambda_client.invoke(FunctionName=FUNCTION,Qualifier="prod",InvocationType="RequestResponse",Payload=json.dumps(event).encode())
    if result.get("FunctionError") or result.get("StatusCode")!=200:
        raise RuntimeError("Evidence candidate invocation failed")
    response=json.loads(result["Payload"].read())
    body=json.loads(response["body"])
    if response["statusCode"]!=200 or body.get("status")!="EVIDENCE_FOUND" or body.get("retrieval_backend")!="FAISS_INDEX_FLAT_IP_COSINE":
        raise RuntimeError("Evidence query did not return cited FAISS evidence")
    return {"response":body,"executed_version":result.get("ExecutedVersion")}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-revision",required=True)
    parser.add_argument("--prefix",required=True)
    parser.add_argument("--region",default="ap-southeast-2")
    parser.add_argument("--apply",action="store_true")
    args=parser.parse_args()
    lam=boto3.client("lambda",region_name=args.region);iam=boto3.client("iam",region_name=args.region)
    if not args.apply:
        alias=lam.get_alias(FunctionName=FUNCTION,Name="prod")
        print(json.dumps({"apply":False,"prod_alias":alias,"required_prefix":args.prefix,"policy":POLICY},indent=2))
        return
    before=configure(lam,iam,expected_revision=args.expected_revision,prefix=args.prefix)
    event={"httpMethod":"POST","pathParameters":{"proxy":"evidence/query"},
           "body":json.dumps({"question":"DP Hughes observed batting record","limit":1})}
    result=readiness(lam,event)
    result["configuration"]=before
    print(json.dumps(result,indent=2))


if __name__=="__main__":main()
