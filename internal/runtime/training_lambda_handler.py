"""
DISHA-1.1 Grand League Model Training Lambda.
Reads Cricsheet data from S3, trains the delivery model, saves artifact to S3.
Zero local disk persistence - everything lives in AWS S3.
"""
import hashlib
import json
import os
import sys
import tempfile
import zipfile

import boto3
from botocore.config import Config

# Add /tmp to path for Lambda layers (scipy, sklearn, numpy)
sys.path.insert(0, '/tmp')
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from gl_engine.intelligence.delivery import train

S3 = boto3.client("s3", config=Config(retries={"max_attempts": 3, "mode": "standard"}))

SOURCE_BUCKET = os.environ["SOURCE_BUCKET"]
SOURCE_PREFIX = os.environ.get("SOURCE_PREFIX", "cricsheet/all/raw/")
DEST_BUCKET = os.environ["DEST_BUCKET"]
DEST_KEY = os.environ.get("DEST_KEY", "models/v1/delivery_model_v1.json")
GENDER = os.environ.get("GENDER", "male")
MIN_ROWS = int(os.environ.get("MIN_ROWS", "50"))


def _download_s3_object(bucket, key, local_path):
    """Download an S3 object to a local temp file."""
    S3.download_file(bucket, key, local_path)


def _list_source_zips(bucket, prefix):
    """List all .zip keys under an S3 prefix."""
    paginator = S3.get_paginator("list_objects_v2")
    keys = []
    for page in paginator.paginate(Bucket=bucket, Prefix=prefix):
        for obj in page.get("Contents", []):
            if obj["Key"].lower().endswith(".zip"):
                keys.append(obj["Key"])
    return keys


def _download_all_zips(bucket, prefix, tmpdir):
    """Download and extract Cricsheet archives into a temporary directory."""
    keys = _list_source_zips(bucket, prefix)
    if not keys:
        raise ValueError(f"No Cricsheet zip files found in s3://{bucket}/{prefix}")
    for key in keys:
        local_zip = os.path.join(tmpdir, os.path.basename(key))
        _download_s3_object(bucket, key, local_zip)
        with zipfile.ZipFile(local_zip) as archive:
            archive.extractall(tmpdir)
        os.unlink(local_zip)
    return tmpdir


def dependency_check():
    """Verify Lambda dependencies without downloading corpora or fitting a model."""
    import numpy
    import scipy
    import sklearn
    import joblib
    from gl_engine.intelligence.delivery import load_model
    return {"status": "DEPENDENCIES_VERIFIED_NOT_MODEL_TRAINED",
            "python": sys.version.split()[0], "numpy": numpy.__version__,
            "scipy": scipy.__version__, "sklearn": sklearn.__version__,
            "joblib": joblib.__version__, "load_model_available": callable(load_model),
            "source_bucket": SOURCE_BUCKET, "dest_bucket": DEST_BUCKET}


def handler(event, context):
    """Train on explicit request, or verify dependencies without training."""
    if event.get("action") == "dependency-check":
        return {"statusCode": 200, "body": json.dumps(dependency_check())}
    # Allow override via event
    gender = event.get("gender", GENDER)
    min_rows = int(event.get("min_rows", MIN_ROWS))
    source_prefix = event.get("source_prefix", SOURCE_PREFIX)

    tmpdir = tempfile.mkdtemp(prefix="disha-train-")
    try:
        # Download and extract the actual Cricsheet archives before local parsing.
        _download_all_zips(SOURCE_BUCKET, source_prefix, tmpdir)
        artifact = train(source=tmpdir, gender=gender, min_rows=min_rows)

        body = json.dumps(artifact, allow_nan=False, sort_keys=True, separators=(",", ":")).encode()
        digest = hashlib.sha256(body).hexdigest()
        dest_key = event.get("dest_key", f"{DEST_KEY}.candidates/{digest}.json")
        dest_uri = f"s3://{DEST_BUCKET}/{dest_key}"
        if dest_key == DEST_KEY:
            raise ValueError("Training cannot publish to the configured model key")
        try:
            S3.put_object(Bucket=DEST_BUCKET, Key=dest_key, Body=body,
                          ContentType="application/json", IfNoneMatch="*")
        except S3.exceptions.ClientError as error:
            if error.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                raise
            existing = S3.get_object(Bucket=DEST_BUCKET, Key=dest_key)["Body"].read()
            if existing != body:
                raise ValueError("Candidate key contains different evidence") from error

        return {
            "statusCode": 200,
            "body": json.dumps({
                "message": "Training complete",
                "model_s3_uri": dest_uri,
                "sha256": digest,
                "version": artifact.get("version"),
                "status": artifact.get("status"),
                "gender": artifact.get("gender"),
                "as_of": artifact.get("as_of"),
                "train_end": artifact.get("train_end"),
                "calibration_end": artifact.get("calibration_end"),
                "archive_sha256": artifact.get("archive_sha256"),
                "counts": artifact.get("counts"),
                "match_counts": artifact.get("match_counts"),
                "metrics": artifact.get("metrics"),
                "source_bucket": SOURCE_BUCKET,
                "source_prefix": source_prefix,
                "dest_bucket": DEST_BUCKET,
                "dest_key": dest_key,
            }, default=str)
        }
    except Exception as exc:
        return {
            "statusCode": 500,
            "body": json.dumps({
                "message": f"Training failed: {str(exc)}",
                "error_type": type(exc).__name__,
            })
        }
    finally:
        # Clean up temp dir (all local files removed)
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)
