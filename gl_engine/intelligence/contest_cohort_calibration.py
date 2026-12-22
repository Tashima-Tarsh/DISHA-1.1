"""Descriptive calibration over immutable, reconciled contest result records.

Source authenticity remains caller-supplied. Synthetic/engineering evidence is
not actual performance evidence; this cannot automatically promote a model.
"""
from collections import defaultdict
from datetime import datetime
import math

from .rank_walk_forward import evaluate, validate_cdf


def aggregate(records):
    if not isinstance(records,list) or len(records)>1000:
        raise ValueError("At most 1000 saved result records")
    groups=defaultdict(list)
    seen=set()
    walk_rows=[]
    excluded=defaultdict(int)
    for record in records:
        report=record.get("report",{})
        if record.get("kind")!="result" or report.get("status")!="COMPLETE_SUPPLIED_LEADERBOARD_RECONCILED":
            excluded["not_reconciled"]+=1
            continue
        source=report.get("result_source","")
        if not isinstance(source,str) or not source.strip() or any(word in source.lower() for word in ("synthetic","engineering","smoke","hypothetical","simulated","proxy","test fixture")):
            excluded["unusable_source"]+=1
            continue
        if report.get("observed_entries")!=report.get("expected_entries") or not report.get("selection_and_score_reconciled"):
            excluded["incomplete_or_unreconciled"]+=1
            continue
        cal=report.get("calibration",{})
        mode=cal.get("status")
        if mode not in ("SINGLE_SUPPLIED_CONTEST_CALIBRATION_OBSERVATION","SINGLE_MODELED_CONTEST_CALIBRATION_OBSERVATION"):
            excluded["no_matching_frozen_prediction"]+=1
            continue
        key=(report.get("platform"),report.get("contest_id"),report.get("match_id"))
        if any(not isinstance(x,str) or not x for x in key):
            raise ValueError("Missing contest identity")
        if key in seen:
            raise ValueError("Use one frozen target per distinct contest")
        times=[datetime.fromisoformat(report[k].replace("Z","+00:00")) for k in ("team_recorded_at","contest_lock_at","result_at")]
        if any(t.tzinfo is None for t in times) or not times[0]<times[1]<times[2]:
            raise ValueError("Invalid frozen contest chronology")
        p,q=cal["predicted_sole_probability"],cal["predicted_tied_probability"]
        if any(type(x) not in (int,float) or not math.isfinite(x) or not 0<=x<=1 for x in (p,q)) or p+q>1+1e-12:
            raise ValueError("Invalid frozen probabilities")
        a,b=report["sole_rank_one"],report["tied_rank_one"]
        if type(a) is not bool or type(b) is not bool or a and b:
            raise ValueError("Invalid observed rank flags")
        size=report.get("expected_entries")
        if type(size) is not int or size < 2:
            raise ValueError("Invalid contest size")
        if type(report.get("rank")) is not int or not 1 <= report["rank"] <= size or (a or b)!=(report["rank"]==1):
            raise ValueError("Observed rank incompatible with flags")
        seen.add(key)
        top5 = cal.get("predicted_top_5_probability")
        top10 = cal.get("predicted_top_10_probability")
        top1pct = cal.get("predicted_top_1_percent_probability")
        if ((top5 is not None and (type(top5) not in (int,float) or not math.isfinite(top5) or not 0<=top5<=1))
                or (top10 is not None and (type(top10) not in (int,float) or not math.isfinite(top10) or not 0<=top10<=1))
                or (top1pct is not None and (type(top1pct) not in (int,float) or not math.isfinite(top1pct) or not 0<=top1pct<=1))):
            raise ValueError("Invalid frozen top-rank probabilities")
        probabilities={"rank_1":min(1.0,p+q),"top_5":top5,"top_10":top10,"top_1_percent":top1pct}
        validate_cdf(probabilities,size)
        walk_rows.append({"platform":key[0],"mode":mode,"match":key[2],
                          "forecast_at":times[0],"result_at":times[2],"size":size,
                          "rank":report["rank"],"probabilities":probabilities})
        top10_actual = report["rank"] <= 10
        top1pct_actual = report["rank"] <= max(1, math.ceil(report["expected_entries"] * .01))
        groups[mode].append((p,q,int(a),int(b),key[2],top10,int(top10_actual),top1pct,int(top1pct_actual),top5,int(report["rank"] <= 5)))
    out={}
    for mode, rows in groups.items():
        n=len(rows)
        def summarize(pi, ai):
            bins=defaultdict(list)
            for row in rows:
                bins[min(9,int(row[pi]*10))].append(row)
            return {"brier":sum((row[pi]-row[ai])**2 for row in rows)/n,
                    "log_loss":-sum(math.log(max(row[pi] if row[ai] else 1-row[pi],1e-15)) for row in rows)/n,
                    "predicted_mean":sum(row[pi] for row in rows)/n,
                    "observed_rate":sum(row[ai] for row in rows)/n,
                    "reliability_bins":[{"bin":k,"count":len(v),
                        "predicted_mean":sum(row[pi] for row in v)/len(v),
                        "observed_rate":sum(row[ai] for row in v)/len(v)} for k,v in sorted(bins.items())]}
        def optional_summarize(pi, ai):
            present = [row for row in rows if row[pi] is not None]
            if not present:
                return {"status": "UNSUPPORTED_LEGACY_RECORDS", "contests": 0}
            n_present = len(present)
            bins=defaultdict(list)
            for row in present:
                bins[min(9,int(row[pi]*10))].append(row)
            return {"contests": n_present,
                    "brier":sum((row[pi]-row[ai])**2 for row in present)/n_present,
                    "log_loss":-sum(math.log(max(row[pi] if row[ai] else 1-row[pi],1e-15)) for row in present)/n_present,
                    "predicted_mean":sum(row[pi] for row in present)/n_present,
                    "observed_rate":sum(row[ai] for row in present)/n_present,
                    "reliability_bins":[{"bin":k,"count":len(v),
                        "predicted_mean":sum(row[pi] for row in v)/len(v),
                        "observed_rate":sum(row[ai] for row in v)/len(v)} for k,v in sorted(bins.items())]}
        out[mode]={"contests":n,"distinct_matches":len({row[4] for row in rows}),
                   "sole_first":summarize(0,2),"tied_first":summarize(1,3),
                   "top_5":optional_summarize(9,10),"top_10":optional_summarize(5,6),"top_1_percent":optional_summarize(7,8)}
    return {"status":"DESCRIPTIVE_CALLER_SUPPLIED_CONTEST_CALIBRATION" if seen else "NO_QUALIFYING_CONTEST_RECORDS",
            "input_records":len(records),"qualifying_records":len(seen),"excluded":dict(excluded),"groups":out,
            "walk_forward":evaluate(walk_rows),
            "source_independently_verified":False,"qualified":False,"guaranteed_rank_one":False}

