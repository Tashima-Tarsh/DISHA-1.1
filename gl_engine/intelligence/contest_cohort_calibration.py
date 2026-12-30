"""Descriptive calibration over immutable, reconciled contest result records.

Source authenticity remains caller-supplied. Synthetic/engineering evidence is
not actual performance evidence; this cannot automatically promote a model.
"""
from collections import defaultdict
from datetime import datetime
import math

from .rank_walk_forward import evaluate, validate_cdf, cutoffs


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
        limits = cutoffs(size)
        tails = {band: cal.get("predicted_" + band + "_probability")
                 for band in ("top_5", "top_10", "top_100", "top_003_percent", "top_1_percent")}
        if any(value is not None and (type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=1)
               for value in tails.values()):
            raise ValueError("Invalid frozen top-rank probabilities")
        probabilities={"rank_1":min(1.0,p+q),**{band: value for band, value in tails.items() if value is not None}}
        validate_cdf(probabilities,size)
        walk_rows.append({"platform":key[0],"mode":mode,"match":key[2],
                          "forecast_at":times[0],"result_at":times[2],"size":size,
                          "rank":report["rank"],"probabilities":probabilities})
        groups[mode].append((p,q,int(a),int(b),key[2],tails["top_10"],int(report["rank"] <= limits["top_10"]),
                             tails["top_1_percent"],int(report["rank"] <= limits["top_1_percent"]),
                             tails["top_5"],int(report["rank"] <= limits["top_5"]),
                             tails["top_100"],int(report["rank"] <= limits["top_100"]),
                             tails["top_003_percent"],int(report["rank"] <= limits["top_003_percent"])))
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
                   "top_5":optional_summarize(9,10),"top_10":optional_summarize(5,6),"top_1_percent":optional_summarize(7,8),
                   "top_100":optional_summarize(11,12),"top_003_percent":optional_summarize(13,14)}
    match_ids={row["match"] for row in walk_rows}
    rank1_matches={row["match"] for row in walk_rows if row["rank"]==1}
    top10_matches={row["match"] for row in walk_rows if row["rank"]<=10}
    # Separate empirical historical fit from prospective proof. Several entries
    # from one fixture cannot count as independent match observations.
    min_distinct = 10  # aligned with MIN_QUALIFYING_CONTESTS=10 in research_runtime_handler.py
    prospective={"distinct_reconciled_matches":len(match_ids),
                 "minimum_distinct_matches":min_distinct,
                 "remaining_matches":max(0,min_distinct-len(match_ids)),
                 "observed_rank1_matches":len(rank1_matches),
                 "observed_top10_matches":len(top10_matches),
                 "rank1_has_event_and_nonevent":0<len(rank1_matches)<len(match_ids),
                 "top10_has_event_and_nonevent":0<len(top10_matches)<len(match_ids),
                 "status":"AWAITING_INDEPENDENT_PLATFORM_SOURCE_VERIFICATION" if len(match_ids)>=min_distinct
                          else "INSUFFICIENT_DISTINCT_PROSPECTIVE_MATCHES",
                 "qualified":False,"source_independently_verified":False}
    return {"status":"DESCRIPTIVE_CALLER_SUPPLIED_CONTEST_CALIBRATION" if seen else "NO_QUALIFYING_CONTEST_RECORDS",
            "input_records":len(records),"qualifying_records":len(seen),"excluded":dict(excluded),"groups":out,
            "walk_forward":evaluate(walk_rows),"prospective_rank_validation":prospective,
            "source_independently_verified":False,"qualified":False,"guaranteed_rank_one":False}

