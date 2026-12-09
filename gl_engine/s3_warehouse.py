"""Centralized S3 cricket intelligence warehouse for DISHA 1.1.

Extends the existing S3EvidenceStore pattern with the warehouse prefix structure
from the PRD. All persistent cricket datasets, derived intelligence, model
artifacts and research evidence reside in S3.

Design (ponytail):
- Build on existing S3EvidenceStore (boto3, AES256, json)
- Parquet for analytical datasets, JSON for manifests/operational records
- Ephemeral local processing only; S3 is authoritative
- No fabrication, no hardcoded production data
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError

from .provenance import unverified_provenance


@dataclass
class S3WarehouseConfig:
    region: str
    bucket: str
    prefix: str = "cricket-intelligence"


class S3CricketWarehouse:
    """S3-backed cricket intelligence warehouse.

    Logical prefix structure (adapted to existing conventions):

        cricket-intelligence/
            manifests/
            raw/{cricsheet,espn,cricbuzz,doosra}/
            normalized/{matches,players,teams,venues,competitions,innings,deliveries,dismissals,squads,playing-xi,toss}/
            intelligence/{player-profiles,player-form,player-battles,batter-bowler-matchups,bowling-phase-analysis,batting-phase-analysis,venue-analysis,pitch-analysis,opposition-analysis,partnership-analysis,dismissal-patterns,player-similarity,team-strength,player-opportunity}/
            features/{pre-match,post-toss,historical,training,inference}/
            models/{registered,checkpoints,evaluations,production}/
            research/{match-reports,evidence,simulations,player-rankings}/
            optimization/{gl,candidate-teams,selected-teams,decision-explanations}/
            monitoring/{provider-health,data-quality,synchronization,reconciliation}/
            quarantine/

    Methods return S3 keys; callers are responsible for reading/writing.
    Temporary files are never authoritative.
    """

    # Warehouse sub-prefixes (relative to prefix)
    RAW = "raw"
    NORMALIZED = "normalized"
    INTELLIGENCE = "intelligence"
    FEATURES = "features"
    MODELS = "models"
    RESEARCH = "research"
    OPTIMIZATION = "optimization"
    MONITORING = "monitoring"
    QUARANTINE = "quarantine"
    MANIFESTS = "manifests"

    RAW_SUBDIRS = ("cricsheet", "espn", "cricbuzz", "doosra")
    NORMALIZED_SUBDIRS = (
        "matches", "players", "teams", "venues", "competitions", "innings",
        "deliveries", "dismissals", "squads", "playing-xi", "toss",
    )
    INTELLIGENCE_SUBDIRS = (
        "player-profiles", "player-form", "player-battles",
        "batter-bowler-matchups", "bowling-phase-analysis", "batting-phase-analysis",
        "venue-analysis", "pitch-analysis", "opposition-analysis",
        "partnership-analysis", "dismissal-patterns", "player-similarity",
        "team-strength", "player-opportunity",
    )
    FEATURE_SUBDIRS = ("pre-match", "post-toss", "historical", "training", "inference")
    MODEL_SUBDIRS = ("registered", "checkpoints", "evaluations", "production")
    RESEARCH_SUBDIRS = ("match-reports", "evidence", "simulations", "player-rankings")
    OPTIMIZATION_SUBDIRS = ("gl", "candidate-teams", "selected-teams", "decision-explanations")
    MONITORING_SUBDIRS = ("provider-health", "data-quality", "synchronization", "reconciliation")

    def __init__(self, config: S3WarehouseConfig):
        self._config = config
        self._lock = threading.RLock()
        self._client = boto3.client(
            "s3",
            region_name=config.region,
            config=Config(retries={"max_attempts": 3, "mode": "standard"}),
        )

    # ------------------------------------------------------------------
    # Key construction
    # ------------------------------------------------------------------
    def _key(self, *parts: str) -> str:
        return "/".join([self._config.prefix, *parts])

    def _manifest_key(self, name: str) -> str:
        return self._key(self.MANIFESTS, f"{name}.json")

    # ------------------------------------------------------------------
    # Warehouse inventory / manifest
    # ------------------------------------------------------------------
    def put_manifest(self, name: str, payload: dict) -> str:
        """Write a JSON manifest (source manifest, sync report, warehouse inventory)."""
        payload = dict(payload)
        payload["warehouse_prefix"] = self._config.prefix
        payload["generated_at"] = datetime.now(timezone.utc).isoformat()
        body = json.dumps(payload, default=str).encode("utf-8")
        key = self._manifest_key(name)
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key

    def get_manifest(self, name: str) -> Optional[dict]:
        key = self._manifest_key(name)
        try:
            response = self._client.get_object(Bucket=self._config.bucket, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "NoSuchKey":
                return None
            raise
        return json.loads(response["Body"].read())

    def warehouse_inventory(self) -> dict:
        """List top-level objects per warehouse prefix (lightweight inventory)."""
        inventory: dict[str, list[str]] = {}
        prefixes = [
            self.RAW, self.NORMALIZED, self.INTELLIGENCE, self.FEATURES,
            self.MODELS, self.RESEARCH, self.OPTIMIZATION, self.MONITORING,
            self.QUARANTINE, self.MANIFESTS,
        ]
        for prefix in prefixes:
            prefix_key = self._key(prefix)
            keys: list[str] = []
            paginator = self._client.get_paginator("list_objects_v2")
            for page in paginator.paginate(Bucket=self._config.bucket, Prefix=prefix_key, MaxKeys=1000):
                for obj in page.get("Contents", []):
                    keys.append(obj["Key"])
            inventory[prefix] = sorted(keys)
        return {
            "bucket": self._config.bucket,
            "region": self._config.region,
            "prefix": self._config.prefix,
            "inventory": inventory,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

    # ------------------------------------------------------------------
    # Raw source data (ephemeral landing zone; not authoritative)
    # ------------------------------------------------------------------
    def put_raw(self, source: str, competition: str, year: str, match_date: str,
                filename: str, payload: bytes, content_type: str = "application/json") -> str:
        key = self._key(self.RAW, source, competition, year, match_date, filename)
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=payload,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )
        return key

    # ------------------------------------------------------------------
    # Normalized datasets (Parquet preferred; JSON fallback)
    # ------------------------------------------------------------------
    def put_normalized(self, category: str, competition: str, year: str,
                       match_date: str, filename: str, payload: bytes,
                       content_type: str = "application/octet-stream") -> str:
        key = self._key(self.NORMALIZED, category, competition, year, match_date, filename)
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=payload,
            ContentType=content_type,
            ServerSideEncryption="AES256",
        )
        return key

    # ------------------------------------------------------------------
    # Intelligence artifacts (JSON)
    # ------------------------------------------------------------------
    def put_intelligence(self, category: str, competition: str, match_id: str,
                         filename: str, payload: dict) -> str:
        key = self._key(self.INTELLIGENCE, category, competition, match_id, filename)
        body = json.dumps(payload, default=str).encode("utf-8")
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key

    def get_intelligence(self, category: str, competition: str, match_id: str,
                         filename: str) -> Optional[dict]:
        key = self._key(self.INTELLIGENCE, category, competition, match_id, filename)
        try:
            response = self._client.get_object(Bucket=self._config.bucket, Key=key)
        except ClientError as exc:
            if exc.response["Error"]["Code"] == "NoSuchKey":
                return None
            raise
        return json.loads(response["Body"].read())

    # ------------------------------------------------------------------
    # Features (Parquet preferred)
    # ------------------------------------------------------------------
    def put_features(self, stage: str, competition: str, match_id: str,
                     filename: str, payload: bytes) -> str:
        key = self._key(self.FEATURES, stage, competition, match_id, filename)
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=payload,
            ContentType="application/octet-stream",
            ServerSideEncryption="AES256",
        )
        return key

    # ------------------------------------------------------------------
    # Models (registry metadata as JSON; artifacts as bytes)
    # ------------------------------------------------------------------
    def put_model_metadata(self, stage: str, model_id: str, metadata: dict) -> str:
        key = self._key(self.MODELS, stage, f"{model_id}.json")
        body = json.dumps(metadata, default=str).encode("utf-8")
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key

    def put_model_artifact(self, stage: str, model_id: str, filename: str,
                           payload: bytes) -> str:
        key = self._key(self.MODELS, stage, model_id, filename)
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=payload,
            ServerSideEncryption="AES256",
        )
        return key

    # ------------------------------------------------------------------
    # Optimization outputs (GL/SL selected teams, candidate teams)
    # ------------------------------------------------------------------
    def put_optimization(self, stage: str, competition: str, match_id: str,
                         filename: str, payload: dict) -> str:
        key = self._key(self.OPTIMIZATION, stage, competition, match_id, filename)
        body = json.dumps(payload, default=str).encode("utf-8")
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key

    # ------------------------------------------------------------------
    # Monitoring / health records (JSON)
    # ------------------------------------------------------------------
    def put_monitoring(self, category: str, match_id: str,
                       filename: str, payload: dict) -> str:
        key = self._key(self.MONITORING, category, match_id, filename)
        body = json.dumps(payload, default=str).encode("utf-8")
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key

    # ------------------------------------------------------------------
    # Quarantine (rejected/unresolved records)
    # ------------------------------------------------------------------
    def put_quarantine(self, category: str, match_id: str,
                       filename: str, payload: dict) -> str:
        key = self._key(self.QUARANTINE, category, match_id, filename)
        body = json.dumps(payload, default=str).encode("utf-8")
        self._client.put_object(
            Bucket=self._config.bucket,
            Key=key,
            Body=body,
            ContentType="application/json",
            ServerSideEncryption="AES256",
        )
        return key


_warehouse_instance: Optional[S3CricketWarehouse] = None
_warehouse_lock = threading.RLock()


def s3_warehouse_config_from_env() -> S3WarehouseConfig:
    import os
    region = os.getenv("AWS_REGION", os.getenv("AWS_DEFAULT_REGION", "ap-southeast-2"))
    bucket = os.getenv("CRICKET_WAREHOUSE_BUCKET", "disha-cricket-intelligence-warehouse")
    prefix = os.getenv("CRICKET_WAREHOUSE_PREFIX", "cricket-intelligence")
    return S3WarehouseConfig(region=region, bucket=bucket, prefix=prefix)


def get_s3_warehouse() -> S3CricketWarehouse:
    global _warehouse_instance
    with _warehouse_lock:
        if _warehouse_instance is None:
            _warehouse_instance = S3CricketWarehouse(s3_warehouse_config_from_env())
        return _warehouse_instance
