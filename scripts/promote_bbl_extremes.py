"""Run from the repository root with PYTHONPATH=gl_engine/intelligence and main release credentials."""
import argparse
import json
import os
from pathlib import Path

from extreme_release import promote

if __name__ == "__main__":
    import boto3
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", type=Path)
    args = parser.parse_args()
    bundled = json.loads(Path("gl_engine/intelligence/bbl_extremes.json").read_text())
    candidate = json.loads(args.candidate.read_text()) if args.candidate else bundled
    print(promote(boto3.client("s3"), os.environ["ARTIFACT_BUCKET"], candidate, bundled,
                  os.environ["GITHUB_SHA"], bootstrap=args.candidate is None))
