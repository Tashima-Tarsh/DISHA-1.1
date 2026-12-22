"""RAG configuration cannot overwrite an unpublished model/runtime configuration."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"infra/aws"))

from configure_evidence_rag import configure


class Waiter:
    def wait(self,**kwargs):pass


class Lambda:
    def __init__(self,*,revision="a"*40,drift=False):
        self.revision=revision;self.drift=drift;self.updated=None
    def get_alias(self,**kwargs):return {"FunctionVersion":"89","Description":f"source={self.revision} artifact_sha256=x"}
    def get_function_configuration(self,**kwargs):
        config={"Environment":{"Variables":{"DATA_BUCKET":"bucket"}},"Role":"arn:aws:iam::1:role/test","RevisionId":"revision-1"}
        if self.drift and not kwargs.get("Qualifier"):config["Environment"]["Variables"]["UNREVIEWED"]="changed"
        return config
    def update_function_configuration(self,**kwargs):self.updated=kwargs
    def get_waiter(self,_):return Waiter()


class IAM:
    def __init__(self):self.policy=None
    def put_role_policy(self,**kwargs):self.policy=kwargs


def test_config_preserves_all_existing_variables_and_does_not_move_alias():
    lam=Lambda();iam=IAM()
    result=configure(lam,iam,expected_revision="a"*40,prefix="rag/v1/bbl-players/"+"b"*64)
    variables=lam.updated["Environment"]["Variables"]
    assert variables["DATA_BUCKET"]=="bucket" and variables["FAISS_EVIDENCE_PREFIX"].endswith("b"*64)
    assert "FunctionVersion" not in lam.updated and iam.policy["PolicyName"]=="EvidenceRag"
    assert result["alias_version"]=="89"


def test_config_refuses_stale_revision_or_unpublished_drift():
    with pytest.raises(RuntimeError,match="not the current prod"):
        configure(Lambda(revision="b"*40),IAM(),expected_revision="a"*40,prefix="rag/v1/bbl-players/"+"b"*64)
    with pytest.raises(RuntimeError,match="drift"):
        configure(Lambda(drift=True),IAM(),expected_revision="a"*40,prefix="rag/v1/bbl-players/"+"b"*64)
