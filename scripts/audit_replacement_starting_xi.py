"""Audit retrospective starting XI recovery for all source fixtures, not only accepted ones."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import zipfile
from gl_engine.intelligence.starting_xi import reconstruct_starting_xi

def run(path):
    rows=[];excluded=[]
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            if not name.endswith(".json") or not Path(name).stem.isdecimal():continue
            raw=z.read(name);d=json.loads(raw);mid=Path(name).stem
            try:r=reconstruct_starting_xi(d)
            except (ValueError,KeyError,TypeError) as exc:
                excluded.append({"match_id":mid,"reason":str(exc)});continue
            rows.append({"match_id":mid,"date":min(d["info"]["dates"]),"source_sha256":hashlib.sha256(raw).hexdigest(),**r})
    return {"archive_sha256":hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "source_matches":len(rows)+len(excluded),"reconstructed_matches":len(rows),
            "with_replacements":sum(bool(r["replacements"]) for r in rows),
            "replacement_reasons":dict(Counter(x["reason"] for r in rows for x in r["replacements"])),
            "exclusions":excluded,"rows":rows,"independent_confirmation":False}
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--output",required=True);a=p.parse_args()
    out=Path(a.output);out.mkdir(parents=True,exist_ok=False)
    summary={}
    for code in ("IPL","ILT20","LPL"):
        r=run(Path(a.root)/(code+".zip"))
        (out/(code+".json")).write_text(json.dumps(r,indent=2))
        summary[code]={k:v for k,v in r.items() if k not in ("rows","exclusions")}
        summary[code]["exclusion_counts"]=dict(Counter(x["reason"] for x in r["exclusions"]))
    (out/"summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary))
if __name__=="__main__":main()
