"""Retrospective practice-result evaluation, not contest entry generation.

Rank is only calculated from an explicitly supplied, complete result set.
Do not infer an actual contest rank from a partial leaderboard or predictions.
"""
from decimal import Decimal, InvalidOperation
from datetime import datetime

def actual_result_report(*, match_id, forecast_cutoff, result_at, result_source,
                         entry_id, expected_participants, entries):
    if not all(isinstance(v,str) and v.strip() for v in (match_id,entry_id,result_source)):
        raise ValueError("Explicit match, entry and result source required")
    before,after=(datetime.fromisoformat(v.replace("Z","+00:00")) for v in (forecast_cutoff,result_at))
    if before.tzinfo is None or after.tzinfo is None or before>=after:
        raise ValueError("Timezone-aware chronological timestamps required")
    if type(expected_participants) is not int or expected_participants<1 or not isinstance(entries,list):
        raise ValueError("Explicit participant count and actual result rows required")
    scores={}
    for row in entries:
        if not isinstance(row,dict) or set(row)!={"entry_id","actual_points"}:
            raise ValueError("Invalid result row")
        key=row["entry_id"]
        if not isinstance(key,str) or not key or key in scores:raise ValueError("Missing or duplicate entry identity")
        try: points=Decimal(str(row["actual_points"]))
        except (InvalidOperation,ValueError):raise ValueError("Invalid actual points")
        if not points.is_finite():raise ValueError("Nonfinite actual points")
        scores[key]=points
    if len(scores)>expected_participants:raise ValueError("More rows than expected participants")
    if entry_id not in scores:raise ValueError("Target entry missing")
    score=scores[entry_id]
    complete=len(scores)==expected_participants
    # Competition ranking, with ties sharing the best rank.
    return {"match_id":match_id,"forecast_cutoff":forecast_cutoff,"result_at":result_at,
            "result_source":result_source,"entry_id":entry_id,"actual_points":str(score),
            "observed_participants":len(scores),"expected_participants":expected_participants,
            "rank":1+sum(v>score for v in scores.values()) if complete else None,
            "tied_entries":sum(v==score for v in scores.values()) if complete else None,
            "status":"COMPLETE_SUPPLIED_RESULT_SET" if complete else "INCOMPLETE_RESULT_SET_RANK_UNAVAILABLE",
            "source_independently_verified":False,
            "historical_forecast_snapshot_verified":False}
