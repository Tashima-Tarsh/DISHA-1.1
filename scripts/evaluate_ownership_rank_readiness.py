#!/usr/bin/env python3
"""Evaluate real supplied ownership/contest evidence without automatic promotion."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))

from gl_engine.intelligence.model_evidence_readiness import evaluate_observed_ownership,evaluate_rank_records


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ownership",help="JSON list of observed ownership snapshots")
    parser.add_argument("--contest-results",help="JSON list of immutable reconciled result records")
    parser.add_argument("--output",required=True)
    args=parser.parse_args()
    if not args.ownership and not args.contest_results:
        parser.error("Supply real ownership and/or reconciled contest-result evidence")
    report={}
    if args.ownership:
        report["ownership"]=evaluate_observed_ownership(json.loads(Path(args.ownership).read_text()))
    if args.contest_results:
        report["contest_rank"]=evaluate_rank_records(json.loads(Path(args.contest_results).read_text()))
    Path(args.output).write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))


if __name__=="__main__":main()
