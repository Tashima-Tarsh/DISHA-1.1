"""Evidence gates for ownership and contest-rank models; promotion remains fail-closed."""
from datetime import datetime

from .contest_cohort_calibration import aggregate


def evaluate_observed_ownership(rows):
    if not isinstance(rows,list) or len(rows)>1000000:
        raise ValueError("Observed ownership rows must be a bounded list")
    matches=set();dates=[];sources=set()
    for row in rows:
        if not isinstance(row,dict):raise ValueError("Invalid ownership evidence")
        match=row.get("match_id");observed=row.get("observed_at");source=row.get("source")
        if not all(isinstance(v,str) and v.strip() for v in (match,observed,source)):
            raise ValueError("Ownership match, timestamp and source required")
        if not isinstance(row.get("selection_pct"),(int,float)) or not 0<=row["selection_pct"]<=100:
            raise ValueError("Observed selection percentage must be 0-100")
        dates.append(datetime.fromisoformat(observed.replace("Z","+00:00")))
        matches.add(match);sources.add(source)
    from .ownership_calibration import fit_ownership_candidate
    calibration=fit_ownership_candidate(rows)
    candidate_created=calibration["candidate"] is not None
    return {"status":calibration["status"] if candidate_created else "BLOCKED_INSUFFICIENT_FORWARD_EVIDENCE",
            "observed":{"rows":len(rows),"distinct_matches":len(matches),"sources":sorted(sources),
                        "first_observed_at":min(dates).isoformat() if dates else None,
                        "last_observed_at":max(dates).isoformat() if dates else None},
            "missing_evidence":(["independent_source_verification","untouched_evaluation","authorized_observed_c_vc_ownership"]
                                if candidate_created else ["chronological_training_cohort","forward_holdout","untouched_evaluation",
                                "simple_baseline_comparison","authorized_observed_c_vc_ownership"]),
            "production_eligible":False,"trained_artifact_created":candidate_created,
            "calibration":calibration,
            "note":("Candidate evaluated on later match groups; independent provenance and production acceptance are still required."
                    if candidate_created else "Observed snapshots are evidence, not a forward-validated ownership model. Sparse snapshots cannot establish generalization.")}


def evaluate_rank_records(records):
    report=aggregate(records)
    if not report["qualifying_records"]:
        return {"status":"BLOCKED_NO_QUALIFYING_CONTEST_OUTCOMES","qualifying_records":0,
                "actual_contest_rank_calibrated":False,"guaranteed_rank_one":False,
                "production_eligible":False,"walk_forward":report["walk_forward"]}
    return {"status":"FORWARD_EVALUATION_REQUIRED","qualifying_records":report["qualifying_records"],
            "actual_contest_rank_calibrated":False,"guaranteed_rank_one":False,"production_eligible":False,
            "walk_forward":report["walk_forward"],
            "note":"Descriptive caller-supplied calibration and research diagnostics do not authorize promotion."}
