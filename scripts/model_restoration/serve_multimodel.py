"""Existing EC2 instance worker. Consumes only content-addressed fixture requests."""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import time
import boto3
from botocore.exceptions import ClientError
from train_multimodel import fixture_predictions,sha

def canonical(obj):return json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--root",required=True)
    p.add_argument("--bucket",required=True)
    p.add_argument("--prefix",required=True)
    a=p.parse_args()
    root=pathlib.Path(a.root); prefix=a.prefix.rstrip("/")+"/"
    live=prefix+"live/"
    s3=boto3.client("s3")
    processed=set()
    last=0
    while True:
        if time.monotonic()-last>15:
            s3.put_object(Bucket=a.bucket,Key=live+"heartbeat.json",Body=canonical({"updated_at":datetime.datetime.now(datetime.timezone.utc).isoformat()}),ContentType="application/json")
            last=time.monotonic()
        for page in s3.get_paginator("list_objects_v2").paginate(Bucket=a.bucket,Prefix=live+"requests/"):
            for item in page.get("Contents",[]):
                key=item["Key"]; ident=pathlib.Path(key).stem
                if not re.fullmatch("[a-f0-9]{64}",ident) or ident in processed or item["Size"]>8192:continue
                target=live+"results/"+ident+".json"
                try:
                    s3.head_object(Bucket=a.bucket,Key=target)
                    processed.add(ident);continue
                except ClientError as exc:
                    if exc.response["Error"]["Code"] not in ("404","NoSuchKey","NotFound"):raise
                raw=s3.get_object(Bucket=a.bucket,Key=key)["Body"].read(8193)
                try:
                    if hashlib.sha256(raw).hexdigest()!=ident:raise ValueError("request hash")
                    req=json.loads(raw)
                    f=req["fixture"]
                    if set(req)-{"specialist","weather"}!={"fixture","manifest_sha256"} or set(f)!={"match_id","date","format","gender","teams"}:raise ValueError("request shape")
                    if f["format"] not in ("t20","odi") or f["gender"] not in ("male","female") or not re.fullmatch("[A-Za-z0-9_-]{1,100}",f["match_id"]):raise ValueError("scope")
                    datetime.date.fromisoformat(f["date"])
                    if len(f["teams"])!=2 or any(len(t)!=11 for t in f["teams"]) or any(not re.fullmatch("[A-Za-z0-9_-]{1,64}",pid) for t in f["teams"] for pid in t):raise ValueError("canonical IDs")
                    bundle=root/(f["format"]+"-"+f["gender"])
                    receipt=json.loads((bundle/"published.json").read_text())
                    digest=receipt["manifest_sha256"]
                    if receipt["status"]!="real_post_cutoff_fixture_smoke" or digest!=req["manifest_sha256"]:raise ValueError("bundle not verified")
                    prediction=fixture_predictions(bundle,f,digest,req.get("specialist","fusion"))
                    if "weather" in req:
                        if not isinstance(req["weather"],dict) or set(req["weather"])!={"competition","venue"}:raise ValueError("weather request shape")
                        from weather_effect import adjust
                        prediction=adjust(prediction,req["weather"],root)
                    response={"status":"completed","request_sha256":ident,"prediction":prediction}
                except (ValueError,KeyError,TypeError,FileNotFoundError):
                    response={"status":"rejected","request_sha256":ident}
                s3.put_object(Bucket=a.bucket,Key=target,Body=canonical(response),ContentType="application/json")
                processed.add(ident)
        time.sleep(2)

if __name__=="__main__":main()
