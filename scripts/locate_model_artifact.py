"""Locate model artifacts by declared scientific scope and checksum."""
import argparse
import hashlib
import json
from pathlib import Path


def locate(root, *, sha256=None, as_of=None):
    results = []
    for path in Path(root).rglob("*.json"):
        try:
            raw = path.read_bytes()
            document = json.loads(raw)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            continue
        if not isinstance(document, dict):
            continue
        if sha256 is not None and hashlib.sha256(raw).hexdigest() == sha256:
            results.append({"path": str(path), "match": "SHA256"})
        elif as_of is not None and document.get("as_of") == as_of:
            results.append({"path": str(path), "match": "AS_OF", "sha256": hashlib.sha256(raw).hexdigest()})
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root")
    parser.add_argument("--sha256")
    parser.add_argument("--as-of")
    args = parser.parse_args()
    print(json.dumps(locate(args.root, sha256=args.sha256, as_of=args.as_of), indent=2))
