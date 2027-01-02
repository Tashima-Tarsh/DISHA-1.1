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
            doc=(manifest.get(Key.split("/")[-2]) if isinstance(manifest,dict) and "status" not in manifest else manifest) if Key.endswith("/manifest.json") else {
                "status":"VALIDATED_WAREHOUSE_CANDIDATE","sql_counts":{"matches":42},
                "expected_counts":{"matches":42},"source_sha256":DIGEST,
                "archive_latest_date":"2026-12-29","validated_at":"2026-12-30T00:00:00Z"}
            return {"Body":io.BytesIO(json.dumps(doc).encode())}
        def list_objects_v2(self, Bucket, Prefix, MaxKeys):
            return {"Contents":[{"Key":Prefix}]} if manifest is not None and ("status" in manifest or Prefix.split("/")[-2] in manifest) else {}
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


def test_buildspec_produces_contextual_t20_and_spell_policy_artifacts():
    spec=json.loads(TEMPLATE["Resources"]["Build"]["Properties"]["Source"]["BuildSpec"])
    commands=spec["phases"]["build"]["commands"]
    train=next(c for c in commands if "gl_engine.intelligence train" in c)
    assert "if [ \"$MATCH_FORMAT\" = T20 ]; then CONTEXTUAL=--contextual" in train
    assert "python -m gl_engine.intelligence train" in train and "$CONTEXTUAL" in train
    assert any("gl_engine.intelligence.spell_intelligence" in c for c in commands)
    assert any("spell-policy.json" in c and "aws s3 cp" in c for c in commands)
    manifest = next(c for c in commands if "manifest.json" in c and "import os,json,pathlib" in c)
    assert "SpellPolicy" in manifest
    assert "'contextual':model.contextual" in manifest
    assert "'regularization_c':model.artifact.get('regularization_c')" in manifest


def test_scheduler_requires_spell_policy_before_reusing_manifest(monkeypatch):
    handler,cb=load(monkeypatch)
    result=handler({},None)
    assert result["automatic_promotion"] is False
    assert "spell-policy.json" in TEMPLATE["Resources"]["Scheduler"]["Properties"]["Code"]["ZipFile"]


def test_one_project_submits_bounded_pair_and_reports_pending_cohorts(monkeypatch):
    handler,cb=load(monkeypatch)
    result=handler({},None)
    assert result["automatic_promotion"] is False
    assert {(x["gender"],x["format"]) for x in result["builds"]}=={
        ("male","T20"),("female","T20")}
    assert result["pending_cohorts"]==["male-ODI","female-ODI"]
    assert len({x["idempotencyToken"] for x in cb.started})==2
    for call in cb.started:
        env={v["name"]:v["value"] for v in call["environmentVariablesOverride"]}
        assert env["CODE_REVISION"]==REV and env["ARCHIVE_SHA"]==DIGEST
        assert env["TRAIN_END"]<env["CALIBRATION_END"]<env["EVIDENCE_BEFORE"]


def test_existing_unverified_manifest_is_not_silently_reused(monkeypatch):
    handler,cb=load(monkeypatch,manifest={"status":"invalid"})
    with pytest.raises(ValueError,match="manifest provenance mismatch"):
        handler({},None)
    assert cb.started==[]


def test_resume_submits_odi_after_both_t20_manifests_are_verified(monkeypatch):
    manifests={g:{"status":"DELIVERY_RESEARCH_ARTIFACT_VALIDATED_NOT_FULL_FANTASY_CERTIFICATION",
                  "source_sha256":DIGEST,"code_revision":REV,"model":{"gender":g,"match_format":"T20"}}
               for g in ("male","female")}
    handler,cb=load(monkeypatch,manifest=manifests)
    result=handler({},None)
    assert {(x["gender"],x["format"]) for x in result["builds"]}=={("male","ODI"),("female","ODI")}
    assert result["verified_cohorts"]==["male","female"]
    assert result["pending_cohorts"]==[]
