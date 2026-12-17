"""Bounded, competition-specific retrospective delivery checks over exposed source data.

Shared nested walk-forward runner; two latest outer seasonal folds per competition
where sufficient chronological source-availability evidence exists. This is not
full-match fantasy validation, independent confirmation or promotion.
"""
import argparse
from collections import Counter, defaultdict
from datetime import date
import gc
import gzip
import hashlib
import json
from pathlib import Path
import zipfile

from gl_engine.intelligence.delivery import OUTCOMES, classify, format_phase
try:
    from .run_bbl_nested_retrospective import run
except ImportError:
    from run_bbl_nested_retrospective import run

LEAGUES={"Indian Premier League":"IPL","International League T20":"ILT20",
         "SA20":"SA20","Pakistan Super League":"PSL","Caribbean Premier League":"CPL",
         "Bangladesh Premier League":"BPL","Lanka Premier League":"LPL"}
COHORTS=tuple(LEAGUES.values())+("IT20","ODI","HUNDRED")


def cohort(info):
    if info.get("gender")!="male":
        return None
    event=(info.get("event") or {}).get("name","")
    kind=info.get("match_type")
    balls=info.get("balls_per_over")
    if "hundred" in event.lower():
        return "HUNDRED" if balls==5 else None
    if balls!=6:
        return None
    if event in LEAGUES and kind=="T20" and info.get("overs")==20:
        return LEAGUES[event]
    if info.get("team_type")=="international":
        if kind in ("T20","IT20") and info.get("overs")==20:
            return "IT20"
        if kind=="ODI" and info.get("overs")==50:
            return "ODI"
    return None


def phase_for(over, code):
    if type(over) is not int:
        raise ValueError("Invalid over or set number")
    if code=="HUNDRED":
        if not 0<=over<20:
            raise ValueError("Invalid five-ball set")
        return "POWERPLAY" if over<5 else "MIDDLE" if over<15 else "DEATH"
    maximum=50 if code=="ODI" else 20
    if not 0<=over<maximum:
        raise ValueError("Invalid over")
    return format_phase(over,"ODI" if code=="ODI" else "T20")


def sha(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for chunk in iter(lambda:f.read(1024*1024),b""):
            h.update(chunk)
    return h.hexdigest()


def partition(source, out):
    counts=Counter(); seen=set()
    writers={c:zipfile.ZipFile(out/(c+".zip"),"x",compression=zipfile.ZIP_DEFLATED) for c in COHORTS}
    try:
        with zipfile.ZipFile(source) as z:
            for name in sorted(z.namelist()):
                mid=Path(name).stem
                if not name.endswith(".json") or not mid.isdecimal():
                    continue
                if mid in seen:
                    raise ValueError("Duplicate source match ID")
                seen.add(mid)
                raw=z.read(name)
                doc=json.loads(raw)
                c=cohort(doc["info"])
                if c:
                    writers[c].writestr(mid+".json",raw)
                    counts[c]+=1
    finally:
        for z in writers.values():z.close()
    return counts


def read_cohort(path, code):
    records=[];excluded=Counter()
    with zipfile.ZipFile(path) as z:
        for name in sorted(z.namelist()):
            raw=z.read(name);doc=json.loads(raw);i=doc["info"]
            if cohort(i)!=code:
                raise ValueError("Cohort contamination")
            if not i.get("dates") or not doc.get("meta",{}).get("created"):
                excluded["MISSING_AVAILABILITY"]+=1
                continue
            if i.get("outcome",{}).get("method"):
                excluded["ADJUSTED_RESULT"]+=1
                continue
            day=min(i["dates"]);available=max(max(i["dates"]),doc["meta"]["created"])
            date.fromisoformat(day);date.fromisoformat(available)
            season=day[:4] if code in ("IT20","ODI") else str(i.get("season",""))
            if not season:
                excluded["MISSING_SEASON"]+=1
                continue
            people=i.get("registry",{}).get("people",{});rows=[]
            for innings in doc.get("innings",[]):
                if innings.get("super_over"):
                    continue
                hit=False
                for over in innings.get("overs",[]):
                    phase=phase_for(over["over"],code)
                    for ball in over.get("deliveries",[]):
                        try:y=classify(ball)
                        except ValueError:
                            y=None
                        extra=ball.get("extras",{})
                        if y is not None and not (hit and y=="WICKET"):
                            bat,bowl=people.get(ball["batter"]),people.get(ball["bowler"])
                            if bat and bowl:rows.append((phase,hit,bat,bowl,OUTCOMES.index(y)))
                        hit="noballs" in extra or (hit and "wides" in extra)
            if rows:
                records.append({"id":Path(name).stem,"season":season,"day":day,"available":available,
                                "hash":hashlib.sha256(raw).hexdigest(),"rows":rows})
            else:excluded["NO_REPRESENTED_DELIVERIES"]+=1
    return records,dict(excluded)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",required=True);p.add_argument("--output",required=True)
    p.add_argument("--outer-folds",type=int,default=2,choices=(1,2,3))
    a=p.parse_args();out=Path(a.output);out.mkdir(exist_ok=False,parents=True)
    partition_dir=out/"cohorts";partition_dir.mkdir()
    counts=partition(a.archive,partition_dir)
    source_sha=sha(a.archive)
    summaries={}
    for c in COHORTS:
        path=partition_dir/(c+".zip");dest=out/c;dest.mkdir()
        base={"competition":c,"source_matches":counts[c],"source_archive_sha256":source_sha,
              "cohort_archive_sha256":sha(path),"promotion":False,"independent_confirmation":"NOT_EXECUTED",
              "full_match_validation":"NOT_EXECUTED","platform_ground_truth":"NOT_EXECUTED",
              "fantasy_scoring_profile":"UNVERIFIED_HUNDRED_PROFILE" if c=="HUNDRED" else ("ODI" if c=="ODI" else "T20"),
              "phase_scope":"FIVE_BALL_SETS_25_75_BALL_CUTS" if c=="HUNDRED" else ("ODI_10_40_OVER_CUTS" if c=="ODI" else "T20_6_15_OVER_CUTS")}
        try:
            records,excluded=read_cohort(path,c)
            report,rows=run(records,max_outer_folds=a.outer_folds)
            report.update(base);report["schema_version"]="disha.competition.nested-retrospective.v1"
            report["source_exclusions"]=excluded
            ci=report["paired_match_bootstrap"]
            report["retrospective_validation"]="PASS" if all(ci[k]["ci95"][1]<0 for k in ("log_loss","brier")) else "FAIL"
            with gzip.open(dest/"out-of-fold.json.gz","wt",encoding="utf-8") as f:json.dump(rows,f,allow_nan=False)
            report["oof_sha256"]=sha(dest/"out-of-fold.json.gz")
            del rows,records
        except (ValueError,KeyError,RuntimeError) as e:
            report={**base,"schema_version":"disha.competition.nested-retrospective.v1",
                    "retrospective_validation":"INSUFFICIENT_EVIDENCE","error":str(e)}
        (dest/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
        summaries[c]={k:report[k] for k in ("source_matches","matches","deliveries","metrics","paired_match_bootstrap","retrospective_validation","error","oof_sha256") if k in report}
        print(json.dumps({c:summaries[c]}),flush=True)
        gc.collect()
    (out/"summary.json").write_text(json.dumps({"source_archive_sha256":source_sha,"outer_folds_max":a.outer_folds,"competitions":summaries,"promotion":False},indent=2,allow_nan=False))
if __name__=="__main__":main()
