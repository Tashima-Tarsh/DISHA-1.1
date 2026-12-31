import json
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
STATUSES = {"VERIFIED_COMPLETE", "IMPLEMENTED_NOT_VERIFIED", "PARTIAL", "NOT_IMPLEMENTED", "FAILED", "BLOCKED", "NOT_APPLICABLE"}

def test_registry_300_rules():
    data = yaml.safe_load((ROOT / "config/intelligence/t20_rules.yaml").read_text())
    rules = data["rules"]
    assert len(rules) == 300
    assert [r["id"] for r in rules] == [f"R{i:03d}" for i in range(1, 301)]
    for r in rules:
        assert r["status"] in STATUSES, r
        assert r["definition"] and r["type"] and r["source_provenance"]
        for k in ("code_path", "test_path", "evidence", "blocker", "next_action"):
            assert k in r
    cov = json.loads((ROOT / ".audit/T20_RULE_COVERAGE.json").read_text())
    assert sum(cov["counts"].values()) == 300
    assert cov["counts"] == {s: sum(1 for r in rules if r["status"] == s) for s in cov["counts"]}
    for f in (".audit/T20_RULE_STATUS.md", ".audit/REMAINING_WORK.md", ".audit/EVIDENCE.json"):
        assert (ROOT / f).exists(), f

    assert cov["rules"] == rules
    md = (ROOT / ".audit/T20_RULE_STATUS.md").read_text()
    assert f"Counts: {cov['counts']}" in md
    for rule in rules:
        assert f"- {rule['id']} [{rule['status']}]" in md


def test_rule_test_evidence_preserves_scientific_status(tmp_path):
    from scripts.build_rule_test_evidence import build
    xml=tmp_path/"tests.xml"
    xml.write_text('<testsuite><testcase classname="intelligence_tests.test_t20_completion" name="test_super_over_ends_at_two_wickets_or_six_balls"/></testsuite>')
    report=build(xml,"test-revision")
    assert len(report["rules"])==300
    rule=next(r for r in report["rules"] if r["id"]=="R145")
    assert rule["software_test_status"]=="MAPPED_TEST_MODULES_PASS_NOT_EMPIRICAL_PROOF"
    assert rule["scientific_status"] in STATUSES
    assert sum(report["counts"].values())==300
