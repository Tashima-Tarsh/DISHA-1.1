"""Record CI test execution for all 300 rules without upgrading empirical claims."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


def build(report_path, revision, registry_path=ROOT / ".audit/T20_RULE_COVERAGE.json"):
    raw = Path(report_path).read_bytes()
    rules = json.loads(Path(registry_path).read_text())["rules"]
    by_module = defaultdict(Counter)
    for case in ET.fromstring(raw).iter("testcase"):
        module = case.get("classname", "").split(".")
        module = next((part for part in reversed(module) if part.startswith("test_")), None)
        if not module:
            continue
        outcome = ("failed" if case.find("failure") is not None or case.find("error") is not None
                   else "skipped" if case.find("skipped") is not None else "passed")
        by_module[module][outcome] += 1
    rows = []
    for rule in rules:
        modules = sorted(set(re.findall(r"\b(test_[A-Za-z0-9_]+)\.py\b", rule.get("test_path") or "")))
        evidence = {module: dict(by_module[module]) for module in modules}
        if any(x.get("failed", 0) for x in evidence.values()):
            status = "TEST_FAILURE"
        elif modules and all(x.get("passed", 0) and not x.get("skipped", 0) for x in evidence.values()):
            status = "MAPPED_TEST_MODULES_PASS_NOT_EMPIRICAL_PROOF"
        else:
            status = "NO_COMPLETE_TEST_EXECUTION_EVIDENCE"
        rows.append({"id": rule["id"], "scientific_status": rule["status"],
                     "software_test_status": status, "test_modules": evidence,
                     "remaining_evidence": rule["blocker"]})
    return {"schema": "disha.rule-test-evidence.v1", "revision": revision,
            "junit_sha256": hashlib.sha256(raw).hexdigest(),
            "scope": "SOFTWARE_TEST_EXECUTION_NOT_PROSPECTIVE_SCIENTIFIC_QUALIFICATION",
            "counts": dict(Counter(row["software_test_status"] for row in rows)), "rules": rows}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--junit", required=True)
    p.add_argument("--revision", required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    Path(args.output).write_text(json.dumps(build(args.junit, args.revision), indent=2) + "\n")
