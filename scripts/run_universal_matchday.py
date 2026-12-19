"""Run a local-to-AWS-worker batch against pre-staged, format-matched artifacts."""
import argparse
import json
from pathlib import Path
from gl_engine.intelligence.pipeline import Fixture
from gl_engine.intelligence.universal_matchday import run_batches, write_bundle

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--fixture",required=True,type=Path)
    p.add_argument("--directory",required=True,type=Path)
    p.add_argument("--output",required=True,type=Path)
    p.add_argument("--simulations",type=int,default=128)
    p.add_argument("--batch-size",type=int,default=128)
    p.add_argument("--seed",type=int,default=42)
    p.add_argument("--allow-population-prior",action="store_true")
    p.add_argument("--phase-artifact",type=Path)
    p.add_argument("--competition")
    p.add_argument("--contest",type=Path,help="JSON containing explicit pool and rules for joint research")
    p.add_argument("--checkpoint-directory",type=Path,help="Worker-local resumable batch directory")
    p.add_argument("--resume",action="store_true",help="Reuse only checksum-verified matching batch checkpoints")
    p.add_argument("--competition-context",type=Path)
    p.add_argument("--competition-context-sha256")
    args=p.parse_args()
    fixture=Fixture.model_validate_json(args.fixture.read_text(encoding="utf-8"))
    contest=json.loads(args.contest.read_text(encoding="utf-8")) if args.contest else None
    report,x=run_batches(fixture,directory=args.directory,n_sims=args.simulations,
                         seed=args.seed,batch_size=args.batch_size,
                         allow_population_prior=args.allow_population_prior,
                         phase_artifact=args.phase_artifact,competition=args.competition,
                         competition_context_path=args.competition_context,
                          competition_context_sha256=args.competition_context_sha256,contest=contest,
                          checkpoint_directory=args.checkpoint_directory,resume=args.resume)

    report=write_bundle(args.output,report,x)
    print(json.dumps({"status":report["status"],"n_sims":report["n_sims"],
                      "audited_innings":report["audited_innings"],"sample_sha256":report["sample_sha256"]}))
if __name__=="__main__":
    main()
