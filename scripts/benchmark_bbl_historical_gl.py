"""Historical Dream11 GL benchmark with strict date-wise rolling predictors.

Uses previously reconstructed relaxed scores and source-listed historical
rosters; NEVER qualifies independent matches or uses frozen candidate files.
No actual contest entry, fantasy credits, platform roles or ownership is
inferred. Conditional retrospective benchmark, not pre-match attestation.
"""
import argparse
from collections import defaultdict
from itertools import groupby
import csv
import hashlib
import json
import math
from pathlib import Path
import statistics

METHODS = ("prior_mean", "prior_recent_upside")


def moments(prior, overall, window=None, shrinkage=3.0):
    n, total, total_sq = overall
    if not n:
        raise ValueError("No earlier observations")
    mean, second = total/n, total_sq/n
    values = list(prior)
    if window is not None:
        values = values[-window:]
    denom = len(values) + shrinkage
    first = (sum(values) + shrinkage*mean)/denom
    second = (sum(x*x for x in values)+shrinkage*second)/denom
    return first, math.sqrt(max(0.0, second-first*first))


def lineup(utilities):
    ordered = sorted(utilities, key=lambda p: (-utilities[p],p))[:11]
    if len(ordered)!=11:
        raise ValueError("11 distinct players required")
    return ordered, ordered[0], ordered[1]


def evaluate_lineup(picks, captain, vice, actual):
    if len(picks)!=11 or len(set(picks))!=11 or captain==vice or captain not in picks or vice not in picks:
        raise ValueError("Invalid XI/C/VC")
    return sum(actual[p] for p in picks) + actual[captain] + .5*actual[vice]


def run(matches, oracle):
    """Predict every day's matches before observing any result from that day."""
    if set(matches)!=set(oracle):
        raise ValueError("Historical matches and mathematical leaderboard differ")
    history = defaultdict(list)
    overall = [0,0.0,0.0]
    records=[]
    skips=[]
    order=sorted(matches,key=lambda mid:(matches[mid]["date"],mid))
    for date, day_iter in groupby(order,key=lambda mid:matches[mid]["date"]):
        day=list(day_iter)
        for mid in day:
            m=matches[mid];actual=m["points"]
            if len(actual)!=22:
                raise ValueError("Exactly 22 historical source-listed points required")
            if not overall[0]:
                skips.append(mid)
                continue
            mean={};upside={}
            for p in actual:
                mean[p],_=moments(history[p],overall)
                mu,sd=moments(history[p],overall,window=10)
                upside[p]=mu+.5*sd
            for name, values in zip(METHODS,(mean,upside)):
                picks,c,v=lineup(values)
                realized=evaluate_lineup(picks,c,v,actual)
                upper=oracle[mid]["maximum"]
                cutoff=oracle[mid]["position100"]
                if realized>upper+1e-8:
                    raise ValueError("Realized XI exceeds mathematical upper bound")
                records.append({
                    "match_id":mid,"date":date,"season":m["season"],"method":name,
                    "players":"|".join(sorted(picks)),"captain_id":c,"vice_id":v,
                    "earlier_player_match_observations":overall[0],
                    "selected_players_with_prior":sum(bool(history[p]) for p in picks),
                    "realized_points":realized,"reconstructed_oracle_points":upper,
                    "position100_points":cutoff,"oracle_gap_points":upper-realized,
                    "meets_position100_score":realized>=cutoff,
                    "player_point_mae":sum(abs(mean[p]-actual[p]) for p in actual)/22,
                })
        # Same-day scorecards are released together, only after every prediction.
        for mid in day:
            for p,x in matches[mid]["points"].items():
                history[p].append(x)
                overall[0]+=1;overall[1]+=x;overall[2]+=x*x
    return records,skips


def load_inputs(player_path,rank_path,manifest):
    if manifest["score_profile"]!="dream11_published_2026_12_03":
        raise ValueError("Unexpected scoring profile")
    matches={}
    with player_path.open(newline="") as f:
        for row in csv.DictReader(f):
            if row["score_status"]!="SCORED_RELAXED_SOURCE_XI" or not row["non_bowler_proxy_points"]:
                continue
            mid=row["match_id"]; x=float(row["non_bowler_proxy_points"])
            if not math.isfinite(x):
                raise ValueError("Invalid historical points")
            m=matches.setdefault(mid,{"date":row["date"],"season":row["season"],"points":{}})
            p=row["player_id"]
            if p in m["points"] or m["date"]!=row["date"]:
                raise ValueError("Duplicate or inconsistent player record")
            m["points"][p]=x
    oracle={}
    with rank_path.open(newline="") as f:
        for row in csv.DictReader(f):
            if int(row["position"]) not in (1,100):
                continue
            key="maximum" if row["position"]=="1" else "position100"
            x=oracle.setdefault(row["match_id"],{})
            if key in x:
                raise ValueError("Duplicate theoretical threshold")
            x[key]=float(row["points"])
    if len(matches)!=manifest["match_status_counts"]["SCORED_RELAXED_SOURCE_XI"]:
        raise ValueError("Scored match count mismatch")
    if any(set(v)!={"maximum","position100"} for v in oracle.values()):
        raise ValueError("Missing leaderboard thresholds")
    return matches,oracle


def summarize(records,skips,manifest):
    metrics={}
    for name in METHODS:
        group=[r for r in records if r["method"]==name]
        if not group: raise ValueError("No evaluated matches")
        metrics[name]={
            "matches":len(group),
            "mean_realized_points":statistics.mean(r["realized_points"] for r in group),
            "median_realized_points":statistics.median(r["realized_points"] for r in group),
            "mean_oracle_gap":statistics.mean(r["oracle_gap_points"] for r in group),
            "median_oracle_gap":statistics.median(r["oracle_gap_points"] for r in group),
            "mean_oracle_points":statistics.mean(r["reconstructed_oracle_points"] for r in group),
            "matches_meeting_position100_score":sum(r["meets_position100_score"] for r in group),
            "mean_selected_players_with_prior":statistics.mean(r["selected_players_with_prior"] for r in group),
            "mean_player_point_mae_prior_mean":statistics.mean(r["player_point_mae"] for r in group),
        }
    return {"schema":"disha.bbl.dream11.rolling-historical-benchmark.v1",
        "scope":"RETROSPECTIVE_SOURCE_ROSTER_CONDITIONAL_NOT_LIVE_PREDICTION_OR_ACTUAL_CONTEST",
        "score_profile":manifest["score_profile"],"source_archive_sha256":manifest["archive_sha256"],
        "source_scored_matches":manifest["match_status_counts"]["SCORED_RELAXED_SOURCE_XI"],
        "first_day_without_history_skips":skips,"metrics":metrics,
        "methodology":{"prior_mean":"all earlier player scores, global-prior pseudocount 3",
            "prior_recent_upside":"earlier last 10 scored appearances; same global-prior pseudocount 3; mean plus 0.5 population standard deviation",
            "selection":"11 distinct highest utility players; highest utility C and second VC; deterministic ID ties",
            "date_gate":"all prediction decisions occur before any outcome from that date enters history",
            "upper_bound":"top-100 reconstructed relaxed field, not actual contest leaderboard",
            "restrictions":"unknown credits, platform positions, ownership, roster eligibility at lock, role scoring and historical rule snapshots; conditional on source-listed roster",
            "frozen_candidate_used":False,"independent_qualification":False},
        "qualification_count_increment":0}


def main():
    p=argparse.ArgumentParser()
    p.add_argument("player_scores",type=Path);p.add_argument("rankings",type=Path)
    p.add_argument("manifest",type=Path);p.add_argument("output",type=Path)
    a=p.parse_args();manifest=json.loads(a.manifest.read_text())
    records,skips=run(*load_inputs(a.player_scores,a.rankings,manifest))
    summary=summarize(records,skips,manifest)
    summary["input_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest()
        for p in (a.player_scores,a.rankings,a.manifest)}
    a.output.mkdir(parents=True,exist_ok=False)
    with (a.output/"match_benchmark.csv").open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]));writer.writeheader();writer.writerows(records)
    (a.output/"benchmark_summary.json").write_text(json.dumps(summary,indent=2))
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()
