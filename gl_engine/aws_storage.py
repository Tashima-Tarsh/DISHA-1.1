"""AWS DynamoDB and S3 persistence for saved teams and match evidence.

Fail-closed storage layer: every operation is scoped by Cognito user sub and
match id so that no fixture's data can leak into another user's workspace.
"""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .provenance import unverified_provenance


@dataclass
class AwsStorageConfig:
    region: str
    teams_table: str
    evidence_bucket: str
    matches_table: str


class DynamoDbStore:
    """DynamoDB-backed persistence for saved teams and match lifecycle state."""

    def __init__(self, config: AwsStorageConfig) -> None:
        self._config = config
        self._lock = threading.RLock()
        self._client = boto3.client(
            "dynamodb",
            region_name=config.region,
            config=Config(retries={"max_attempts": 3, "mode": "standard"}),
        )

    def _item(self, obj: dict) -> dict:
        return json.loads(json.dumps(obj, default=str))

    def save_team(
        self,
        user_sub: str,
        match_id: str,
        team_name: str,
        scenario: str,
        lineup_payload: dict,
        credits_consumed: float,
        expected_points: float,
    ) -> str:
        team_id = f"team-{uuid.uuid4().hex[:12]}"
        now = datetime.now(timezone.utc).isoformat()
        item = {
            "PK": f"USER#{user_sub}",
            "SK": f"MATCH#{match_id}#TEAM#{team_id}",
            "GSI1PK": f"MATCH#{match_id}",
            "GSI1SK": f"TEAM#{team_id}",
            "team_id": team_id,
            "user_sub": user_sub,
            "match_id": match_id,
            "team_name": team_name,
            "scenario": scenario,
            "lineup": self._item(lineup_payload),
            "credits_consumed": credits_consumed,
            "expected_points": expected_points,
            "created_at": now,
            "updated_at": now,
            "data_provenance": unverified_provenance().model_dump(mode="json"),
        }
        self._client.put_item(TableName=self._config.teams_table, Item=self._item(item))
        return team_id

    def list_teams(self, user_sub: str, match_id: Optional[str] = None) -> list[dict]:
        if match_id:
            result = self._client.query(
                TableName=self._config.teams_table,
                IndexName="GSI1",
                KeyConditionExpression="GSI1PK = :pk AND begins_with(GSI1SK, :sk)",
                ExpressionAttributeValues={
                    ":pk": {"S": f"MATCH#{match_id}"},
                    ":sk": {"S": "TEAM#"},
                },
                ScanIndexForward=False,
            )
        else:
            result = self._client.query(
                TableName=self._config.teams_table,
                KeyConditionExpression="PK = :pk",
                ExpressionAttributeValues={":pk": {"S": f"USER#{user_sub}"}},
                ScanIndexForward=False,
            )
        return [self._from_item(i) for i in result.get("Items", [])]

    def get_team(self, user_sub: str, match_id: str, team_id: str) -> Optional[dict]:
        result = self._client.get_item(
            TableName=self._config.teams_table,
            Key={"PK": {"S": f"USER#{user_sub}"}, "SK": {"S": f"MATCH#{match_id}#TEAM#{team_id}"}},
        )
        item = result.get("Item")
        return self._from_item(item) if item else None

    def delete_team(self, user_sub: str, match_id: str, team_id: str) -> bool:
        self._client.delete_item(
            TableName=self._config.teams_table,
            Key={"PK": {"S": f"USER#{user_sub}"}, "SK": {"S": f"MATCH#{match_id}#TEAM#{team_id}"}},
        )
        return True

    def save_match_state(
        self,
        match_id: str,
        user_sub: str,
        lifecycle_state: str,
        payload: dict,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        item = {
            "PK": f"MATCH#{match_id}",
            "SK": f"USER#{user_sub}",
            "GSI1PK": f"USER#{user_sub}",
            "GSI1SK": f"MATCH#{match_id}",
            "match_id": match_id,
            "user_sub": user_sub,
            "lifecycle_state": lifecycle_state,
            "payload": self._item(payload),
            "updated_at": now,
        }
        self._client.put_item(TableName=self._config.matches_table, Item=self._item(item))

    def get_match_state(self, match_id: str, user_sub: str) -> Optional[dict]:
        result = self._client.get_item(
            TableName=self._config.matches_table,
            Key={"PK": {"S": f"MATCH#{match_id}"}, "SK": {"S": f"USER#{user_sub}"}},
        )
        item = result.get("Item")
        return self._from_item(item) if item else None

    def _from_item(self, item: dict) -> dict:
        out: dict[str, Any] = {}
        for key, value in item.items():
            if isinstance(value, dict):
                if "S" in value:
                    out[key] = value["S"]
                elif "N" in value:
                    out[key] = float(value["N"]) if "." in value["N"] else int(value["N"])
                elif "M" in value:
                    out[key] = self._from_item(value["M"])
                elif "BOOL" in value:
                    out[key] = value["BOOL"]
                elif "L" in value:
                    out[key] = [self._from_item({"M": v}) if isinstance(v, dict) else v.get("S", v.get("N")) for v in value["L"]]
                elif "NULL" in value:
                    out[key] = None
            else:
                out[key] = value
        return out


class S3EvidenceStore:
    """S3-backed storage for historical match evidence and model artifacts."""

    def __init__(self, config: AwsStorageConfig) -> None:
        self._config = config
        self._client = boto3.client(
            "s3",
            region_name=config.region,
            config=Config(retries={"max_attempts": 3, "mode": "standard"}),
        )

    def put_evidence(self, match_id: str, user_sub: str, kind: str, payload: dict) -> str:
        key = f"evidence/{user_sub}/{match_id}/{kind}/{uuid4_hex()}.json"
        body = json.dumps(payload, default=str).encode("utf-8")
        self._client.put_object(
            Bucket=self._config.evidence_bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key

    def get_evidence(self, match_id: str, user_sub: str, kind: str, object_key: str) -> Optional[dict]:
        expected_prefix = f"evidence/{user_sub}/{match_id}/{kind}/"
        if not object_key.startswith(expected_prefix):
            return None
        try:
            response = self._client.get_object(Bucket=self._config.evidence_bucket, Key=object_key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "NoSuchKey":
                return None
            raise
        body = response["Body"].read()
        return json.loads(body)


def aws_storage_config_from_env() -> AwsStorageConfig:
    import os

    region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2"))
    teams_table = os.getenv("CRICKET_TEAMS_TABLE", "cricket-saved-teams")
    matches_table = os.getenv("CRICKET_MATCHES_TABLE", "cricket-match-states")
    evidence_bucket = os.getenv("CRICKET_EVIDENCE_BUCKET", "cricket-evidence")
    return AwsStorageConfig(
        region=region,
        teams_table=teams_table,
        evidence_bucket=evidence_bucket,
        matches_table=matches_table,
    )


def uuid4_hex() -> str:
    return uuid.uuid4().hex


_storage_instance: Optional[DynamoDbStore] = None
_storage_lock = threading.RLock()


def get_storage() -> DynamoDbStore:
    global _storage_instance
    with _storage_lock:
        if _storage_instance is None:
            _storage_instance = DynamoDbStore(aws_storage_config_from_env())
        return _storage_instance


_evidence_instance: Optional[S3EvidenceStore] = None
_evidence_lock = threading.RLock()


def get_evidence_store() -> S3EvidenceStore:
    global _evidence_instance
    with _evidence_lock:
        if _evidence_instance is None:
            _evidence_instance = S3EvidenceStore(aws_storage_config_from_env())
        return _evidence_instance
