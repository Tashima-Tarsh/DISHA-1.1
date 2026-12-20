import copy
import hashlib
import io
import json

import pytest

from gl_engine.intelligence.upstream_sources import DEFAULT_CATALOG, EXCLUDED, load_catalog, verify_s3


def test_catalog_pins_and_exclusions():
    catalog = load_catalog()
    assert set(catalog["excluded"]) == EXCLUDED
    archived = [s for s in catalog["sources"] if s["status"] == "ARCHIVED_READBACK_VERIFIED"]
    assert len(archived) == 6
    assert len([s for s in archived if s["kind"] == "upstream_repository"]) == 2
    assert len([s for s in archived if s["kind"] == "register_csv"]) == 4
    assert len([s for s in catalog["sources"] if s["status"] == "PINNED_REFERENCE_LICENSE_UNDECLARED"]) == 2


def test_reference_only_cannot_claim_archive(tmp_path):
    catalog = load_catalog()
    source = next(s for s in catalog["sources"] if s["status"] == "PINNED_REFERENCE_LICENSE_UNDECLARED")
    source["s3_key"] = "made-up"
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps(catalog), encoding="utf-8")
    with pytest.raises(ValueError, match="Reference-only"):
        load_catalog(path)


def test_verify_reads_bytes_and_skips_reference_only():
    data = b"test upstream bytes"
    catalog = load_catalog()
    source = copy.deepcopy(next(s for s in catalog["sources"] if s["status"] == "ARCHIVED_READBACK_VERIFIED"))
    source["sha256"] = hashlib.sha256(data).hexdigest()
    ref = next(s for s in catalog["sources"] if s["status"] == "SOURCE_REFERENCE_ONLY")
    catalog["sources"] = [source, ref]

    class S3:
        def get_object(self, *, Bucket, Key):
            assert Bucket == catalog["s3_bucket"]
            assert Key == source["s3_key"]
            return {"Body": io.BytesIO(data)}

    assert verify_s3(catalog, S3())[0]["sha256"] == source["sha256"]
    source["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="digest mismatch"):
        verify_s3(catalog, S3())
