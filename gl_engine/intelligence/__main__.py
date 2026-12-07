"""Direct local command-line entry point. No default fixture or substitute data."""
import argparse
import json
from pathlib import Path
from datetime import date
from .evidence import build_evidence
from .runtime import catalog
from .delivery import train, save_json
from .pipeline import Fixture, analyze_fixture, storage, MODEL_FIELDS


def main(argv=None):
    parser=argparse.ArgumentParser(description="STRIKE//OS intelligence")
    sub=parser.add_subparsers(dest="command")
    sub.add_parser("catalog")
    t=sub.add_parser("train",help="Fit and evaluate a model from a supplied Cricsheet archive")
    t.add_argument("--source",required=True)
    t.add_argument("--gender",required=True,choices=["male","female"])
    t.add_argument("--format",choices=["T20","ODI","T10"],default="T20")
    t.add_argument("--refit-all",action="store_true")
    t.add_argument("--contextual",action="store_true")
    t.add_argument("--train-end")
    t.add_argument("--calibration-end")
    t.add_argument("--directory")
    e=sub.add_parser("index-evidence",help="Build player identity and opportunity evidence from local archives")
    e.add_argument("--source",action="append",required=True)
    e.add_argument("--gender",required=True,choices=["male","female"])
    e.add_argument("--format",choices=["T20","ODI","T10"],default="T20")
    e.add_argument("--registry",help="Optional official Cricsheet people.csv")
    e.add_argument("--before",type=date.fromisoformat)
    e.add_argument("--directory")
    a=sub.add_parser("analyze",help="Analyze a confirmed, explicitly supplied T20 fixture")
    a.add_argument("--fixture",required=True)
    a.add_argument("--directory")
    a.add_argument("--simulations",type=int,default=100)
    a.add_argument("--seed",type=int,default=42)
    args=parser.parse_args(argv)
    if args.command in (None,"catalog"):
        print(json.dumps(catalog(),indent=2)); return 0
    try:
        if args.command=="train":
            result=train(args.source,gender=args.gender,train_end=args.train_end,
                         calibration_end=args.calibration_end,match_format=args.format,refit_all=args.refit_all,contextual=args.contextual)
            path=storage(args.directory)/f"{args.gender}{('-' + args.format) if args.format!='T20' else ''}.json"
            save_json(path,result)
            print(json.dumps({k:result[k] for k in MODEL_FIELDS},indent=2,allow_nan=False))
        elif args.command=="index-evidence":
            result=build_evidence(args.source,gender=args.gender,registry=args.registry,before=args.before,match_format=args.format)
            save_json(storage(args.directory)/f"{args.gender}{('-' + args.format) if args.format!='T20' else ''}-evidence.json",result)
            print(json.dumps({k:v for k,v in result.items() if k not in ("aliases","players")},indent=2))
        else:
            fixture=Fixture.model_validate_json(Path(args.fixture).read_text(encoding="utf-8"))
            result=analyze_fixture(fixture,directory=args.directory,n_sims=args.simulations,seed=args.seed)
            print(json.dumps(result,indent=2,allow_nan=False))
        return 0
    except (ValueError, OSError, KeyError, RuntimeError) as exc:
        parser.exit(2,f"Intelligence execution refused: {exc}\n")


if __name__=="__main__":
    raise SystemExit(main())
