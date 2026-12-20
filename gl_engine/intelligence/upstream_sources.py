"""Read-only, hash-bound access to preserved upstream source artifacts.

No archive is extracted or executed; reference-only sources are never fetched.
This supports provenance and reuse, not a claim of predictive validation.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

DEFAULT_CATALOG = Path(__file__).resolve().parents[2] / "internal/config/upstream_sources_20261220.json"
EXCLUDED = {"actual_contest_ownership_dataset", "measured_pitch_specific_characteristics",
            "detailed_fielding_opportunity_dataset"}
HASH = re.compile(r"[0-9a-f]{64}")
REVISION = re.compile(r"[0-9a-f]{40}")
ID = re.compile(r"[A-Za-z0-9_-]+")
STATES = {"ARCHIVED_READBACK_VERIFIED", "PINNED_REFERENCE_LICENSE_UNDECLARED", "SOURCE_REFERENCE_ONLY"}


def load_catalog(path=DEFAULT_CATALOG):
    with open(path, encoding="utf-8") as handle:
        catalog = json.load(handle)
    if catalog.get("schema") != "disha.upstream-source-catalog.v1" or catalog.get("project") != "DISHA-1.1":
        raise ValueError("Wrong upstream catalog")
    if catalog.get("s3_bucket") != "disha11-cricket-data-prod" or catalog.get("s3_region") != "ap-southeast-2":
        raise ValueError("Wrong DISHA-1.1 evidence store")
    if catalog.get("s3_prefix") != "gl_research/upstream/20261220/" or set(catalog.get("excluded", [])) != EXCLUDED:
        raise ValueError("Unexpected upstream scope")
    sources = catalog.get("sources")
    if not isinstance(sources, list) or not sources:
        raise ValueError("Upstream sources required")
    seen = set()
    for source in sources:
        identity = source.get("id", "")
        if not ID.fullmatch(identity) or identity in seen or identity in EXCLUDED:
            raise ValueError("Invalid or duplicate source id")
        seen.add(identity)
        link = urlsplit(source.get("url", ""))
        if link.scheme != "https" or not link.hostname or link.username or link.password:
            raise ValueError("HTTPS source URL required")
        if source.get("status") not in STATES:
            raise ValueError("Unknown upstream status")
        if source.get("kind") == "upstream_repository" and not REVISION.fullmatch(source.get("revision", "")):
            raise ValueError("Exact upstream commit required")
        if source["status"] == "ARCHIVED_READBACK_VERIFIED":
            digest = source.get("sha256", "")
            key = source.get("s3_key", "")
            if (not source.get("license") or not HASH.fullmatch(digest)
                    or not key.startswith(catalog["s3_prefix"])
                    or digest not in key or ".." in key.split("/")):
                raise ValueError("Invalid licensed content-addressed artifact")
        elif any(key in source for key in ("s3_key", "sha256", "gitlink")):
            raise ValueError("Reference-only source cannot claim archive")
    return catalog


def verify_s3(catalog, client):
    """Read actual objects, hash their bytes, and fail on any mismatch."""
    result = []
    for source in catalog["sources"]:
        if source["status"] != "ARCHIVED_READBACK_VERIFIED":
            continue
        response = client.get_object(Bucket=catalog["s3_bucket"], Key=source["s3_key"])
        stream = response["Body"]
        digest = hashlib.sha256()
        size = 0
        try:
            while True:
                block = stream.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
                size += len(block)
        finally:
            stream.close()
        if digest.hexdigest() != source["sha256"]:
            raise ValueError("Artifact digest mismatch: " + source["id"])
        result.append({"id": source["id"], "bytes": size,
                       "sha256": digest.hexdigest(), "status": "READBACK_VERIFIED"})
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--catalog", type=Path, default=DEFAULT_CATALOG)
    parser.add_argument("--verify-s3", action="store_true", help="Read and hash the archived S3 objects")
    args = parser.parse_args()
    catalog = load_catalog(args.catalog)
    result = {"project": catalog["project"], "source_count": len(catalog["sources"]),
              "reference_count": sum(s["status"] != "ARCHIVED_READBACK_VERIFIED" for s in catalog["sources"]),
              "archived_count": sum(s["status"] == "ARCHIVED_READBACK_VERIFIED" for s in catalog["sources"]),
              "excluded": catalog["excluded"]}
    if args.verify_s3:
        import boto3
        result["verified"] = verify_s3(catalog, boto3.client("s3", region_name=catalog["s3_region"]))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
