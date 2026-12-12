import hashlib
import io
import json
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from gl_engine.gl_evidence_gate import inspect_run, REQUIRED_ARTIFACTS

OWNER = "111111111111"
CALLER = "222222222222"
ROOT = "gl_research/runs/match-1/run-1/"

class FakeS3:
    def __init__(self, objects):
        self.objects = objects
        self.calls = []

    def get_object(self, **args):
        self.calls.append(args)
        value = self.objects[args["Key"]]
        return {"Body": io.BytesIO(value), "ContentLength": len(value)}

class FakeSTS:
    def __init__(self, account):
        self.account = account

    def get_caller_identity(self):
        return {"Account": self.account}

class FakeSession:
    def __init__(self, objects, account=CALLER):
        self.s3 = FakeS3(objects)
        self.sts = FakeSTS(account)

    def client(self, name):
        return {"s3": self.s3, "sts": self.sts}[name]

def fixture():
    now = datetime.now(timezone.utc)
    doc = {"schema_version": 1, "project": "DISHA-1.1", "match_id": "match-1", "run_id": "run-1",
           "status": "COMPLETED", "confirmed_participants": True, "designated_roles_verified": True,
           "simulation_count": 2000, "contest_capacity": 200000, "toss": {"batting_first": "REN"},
           "model_version": "model-v1", "scoring_version": "scoring-v1", "source_sha256": "a"*64,
           "player_ids": [f"p{i}" for i in range(22)],
           "input_cutoff": (now-timedelta(minutes=5)).isoformat(), "completed_at": now.isoformat(),
           "artifacts": {}}
    objects = {}
    for kind in REQUIRED_ARTIFACTS:
        body = (kind + " test fixture").encode()
        name = kind + ".json"
        objects[ROOT + name] = body
        doc["artifacts"][kind] = {"filename": name, "sha256": hashlib.sha256(body).hexdigest(),
                                  "size": len(body), "version_id": "test-version"}
    return doc, objects

def check(doc, objects, account=CALLER):
    objects[ROOT+"manifest.json"] = json.dumps(doc).encode()
    session = FakeSession(objects, account)
    result = inspect_run(session, bucket="test-bucket", owner=OWNER, expected_account=CALLER,
                         match_id="match-1", run_id="run-1")
    return result, session

def test_verified_artifacts_are_not_prediction_certification():
    d, o = fixture()
    r, s = check(d, o)
    assert r["status"] == "EVIDENCE_READY_FOR_REVIEW"
    assert r["predictive_certification"] is False
    assert set(r["artifacts"]) == set(REQUIRED_ARTIFACTS)
    assert all(c["ExpectedBucketOwner"] == OWNER for c in s.s3.calls)
    assert all(c.get("VersionId") == "test-version" for c in s.s3.calls[1:])

def test_wrong_account_stops_before_s3():
    r, s = check(*fixture(), account=OWNER)
    assert r["status"] == "BLOCKED" and r["stage"] == "identity"
    assert not s.s3.calls

def test_wrong_match_or_unconfirmed_participants_blocks():
    for patch in ({"match_id": "wrong"}, {"confirmed_participants": False},
                  {"designated_roles_verified": False}, {"status": "RUNNING"}):
        d, o = fixture()
        d.update(patch)
        r, _ = check(d, o)
        assert r["status"] == "BLOCKED" and r["stage"] == "manifest"

def test_missing_joint_matrix_blocks():
    d, o = fixture()
    del o[ROOT + "joint_scores.json"]
    r, _ = check(d, o)
    assert r["status"] == "BLOCKED" and r["stage"] == "joint_scores"

def test_modified_matrix_blocks():
    d, o = fixture()
    k = ROOT + "joint_scores.json"
    o[k] = b"X" * len(o[k])
    r, _ = check(d, o)
    assert r["status"] == "BLOCKED" and r["stage"] == "joint_scores"

def test_cross_prefix_artifact_and_missing_version_block():
    for patch in ({"filename": "../payments.json"}, {"version_id": "null"}):
        d, o = fixture()
        d["artifacts"]["joint_scores"].update(patch)
        r, _ = check(d, o)
        assert r["status"] == "BLOCKED" and r["stage"] == "manifest"
