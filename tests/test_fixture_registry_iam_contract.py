"""The registry cache key used by the feed must be writable by its runtime role."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_registry_cache_is_in_fixture_catalog_object_policy():
    from gl_engine.intelligence.fixture_feed import REGISTRY_KEY

    template = json.loads((ROOT / "infra/aws/model-research-runtime.json").read_text())
    policies = template["Resources"]["Role"]["Properties"]["Policies"]
    fixture = next(p for p in policies if p["PolicyName"] == "FixtureCatalog")
    resources = [resource for statement in fixture["PolicyDocument"]["Statement"]
                 for resource in statement["Resource"]]
    bucket = "arn:aws:s3:::disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/"
    assert bucket + REGISTRY_KEY in resources
