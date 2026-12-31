"""Verify the single deployed scheduler's four candidate cohorts and failure boundaries."""
import io
import json
from pathlib import Path
from types import SimpleNamespace

import boto3
import pytest

TEMPLATE=json.loads(Path("infra/aws/weekly-candidate-training.json").read_text())
REV="a"*40
DIGEST="b"*64


def load(monkeypatch, manifest=None):
    class S3:
        def get_paginator(self, operation):
            assert operation=="list_objects_v2"
            return SimpleNamespace(paginate=lambda **_: [{"Contents":[{"Key":"refresh/candidates/current.json"}]}])
        def get_object(self, Bucket, Key):
            doc=manifest if Key.endswith("/manifest.json") else {
                "status":"VALIDATED_WAREHOUSE_CANDIDATE","sql_counts":{"matches":42},
                "expected_counts":{"matches":42},"source_sha256":DIGEST,
                "archive_latest_date":"2026-12-29","validated_at":"2026-12-30T00:00:00Z"}
            return {"Body":io.BytesIO(json.dumps(doc).encode())}
        def list_objects_v2(self, Bucket, Prefix, MaxKeys):
            return {"Contents":[{"Key":Prefix}]} if manifest is not None else {}
        def head_object(self, **kwargs):
            return {"ContentLength":1}
    class CB:
        def __init__(self): self.started=[]
        def list_builds_for_project(self, **kwargs):return {"ids":[]}
        def start_build(self, **kwargs):
            self.started.append(kwargs)
            return {"build":{"id":str(len(self.started))}}
    cb=CB()
    monkeypatch.setattr(boto3,"client",lambda name: S3() if name=="s3" else cb)
    for k,v in {"BUCKET":"test","PROJECT":"test","REVISION":REV,"ACTIVE":DIGEST}.items():
        monkeypatch.setenv(k,v)
    ns={}
    exec(TEMPLATE["Resources"]["Scheduler"]["Properties"]["Code"]["ZipFile"],ns)
    return ns["handler"],cb


def test_one_project_submits_all_four_cohorts_with_pinned_revision(monkeypatch):
    handler,cb=load(monkeypatch)
    result=handler({},None)
    assert result["automatic_promotion"] is False
    assert {(x["gender"],x["format"]) for x in result["builds"]}=={
        ("male","T20"),("female","T20"),("male","ODI"),("female","ODI")}
    assert len({x["idempotencyToken"] for x in cb.started})==4
    for call in cb.started:
        env={v["name"]:v["value"] for v in call["environmentVariablesOverride"]}
        assert env["CODE_REVISION"]==REV and env["ARCHIVE_SHA"]==DIGEST
        assert env["TRAIN_END"]<env["CALIBRATION_END"]<env["EVIDENCE_BEFORE"]


def test_existing_unverified_manifest_is_not_silently_reused(monkeypatch):
    handler,cb=load(monkeypatch,manifest={"status":"invalid"})
    with pytest.raises(ValueError,match="manifest provenance mismatch"):
        handler({},None)
    assert cb.started==[]
