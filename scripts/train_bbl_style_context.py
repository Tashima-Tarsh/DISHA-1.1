#!/usr/bin/env python3
"""Reproduce the two BBL style context artifacts from the local scorecard archive and verified profiles."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from gl_engine.intelligence.opening_pair_model import train_file
from gl_engine.intelligence.style_matchup_model import fit_archive


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive",default="data/cricsheet/bbl_json.zip")
    parser.add_argument("--styles",default="gl_engine/intelligence/player_styles_verified.csv")
    parser.add_argument("--cutoff",required=True)
    parser.add_argument("--output-dir",default="gl_engine/intelligence")
    args=parser.parse_args()
    root=Path(args.output_dir)
    opening=train_file(args.archive,args.styles,root/"opening_pair_model.json",args.cutoff)
    style=fit_archive(args.archive,args.styles,args.cutoff)
    (root/"style_matchup_model.json").write_text(json.dumps(style,sort_keys=True,indent=2)+"\n")
    print(json.dumps({"opening":opening,"style_coverage":style["covered_classified_deliveries"],
                      "style_eligible_groups":[key for key,g in style["groups"].items() if g["eligible"]]},indent=2))


if __name__=="__main__":main()
