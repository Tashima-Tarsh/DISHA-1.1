"""Empirical opponent-rank CDF learned from all clean archived ranked XI rows.

A conditional historical field prior is separate from scenario rank frequencies.
The full-population likelihood estimates describe past opponents given their
observed ownership profile. They do not certify the score simulator or create
prospective rank odds for a newly recommended lineup.
"""
from functools import lru_cache
from pathlib import Path
import json
import math
import numpy as np

@lru_cache(maxsize=1)
def artifact():
    p=Path(__file__).resolve().parent.parent/"data"/"hero11_full_opponent_rank.json"
    obj=json.loads(p.read_text())
    if obj["schema"]!="disha.hero11-full-opponent-rank.v1":
        raise ValueError("Unknown opponent rank calibration artifact")
    return obj

def cutoffs(spots, model):
    return {name:min(spots,v if isinstance(v,int) else max(1,math.floor(spots*v)))
            for name,v in model["thresholds"].items()}

def cell_index(c, v, sel, sub20, model):
    bins=[np.searchsorted(b,x,side="right") for b,x in zip(model["bins"],(c,v,sel,sub20))]
    return np.ravel_multi_index(bins,tuple(model["dims"]))

def historical_cdf(c, v, sel, sub20, spots, model=None):
    model=model or artifact()
    limits=cutoffs(spots,model)
    features=np.asarray([c,v,sel,sub20],float)
    if not np.isfinite(features).all() or (features[:3]<0).any() or (features[:3]>1).any():
        raise ValueError("Finite ownership shares in [0,1] required")
    idx=cell_index(c,v,sel,sub20,model)
    rate=np.array(list(limits.values()),float)/spots
    matrix=np.minimum(1.,np.asarray(model["lift"])[idx]*rate)
    order=np.argsort(list(limits.values()),kind="stable")
    monotonic=np.maximum.accumulate(matrix[...,order],axis=-1)
    for j in range(len(order)-1,0,-1):
        if list(limits.values())[order[j]]==list(limits.values())[order[j-1]]:
            monotonic[...,j-1]=monotonic[...,j]
    matrix[...,order]=monotonic
    return {k:matrix[...,i] if model["eligible"][i] else None for i,k in enumerate(limits)}

def candidate_scores(rows,candidates,request,selection_field=None):
    from .generated_contest import scoring_rows, _hero11_scoring_scope
    rows=scoring_rows(rows,request,selection_field)
    if not _hero11_scoring_scope(rows,request) or request.get("hero11_match_date","")<="2026-12-29":
        return None
    model=artifact()
    s=np.asarray([float(r["ownership"] or 0)/100 for r in rows])
    c=np.asarray([float(r["captain_ownership"] or 0)/100 for r in rows])
    v=np.asarray([float(r["vice_ownership"] or 0)/100 for r in rows])
    xi=np.asarray([z[2] for z in candidates],int)
    if not len(xi):return None
    return historical_cdf(c[[z[3] for z in candidates]],v[[z[4] for z in candidates]],
                          s[xi].mean(1),(s[xi]<.20).sum(1),request["spots"],model)

def objective_score(scores,objective):
    if scores is None:return None
    # Historical rank1 is not sole-first probability. It may support the
    # shared first rank objective, never claim unshared payout odds.
    key={"sole_first":"rank1","shared_first":"rank1","top_5":"top5","top_10":"top10",
         "top_100":"top100","top_003_percent":"top003pct"}.get(objective,"top10")
    return scores.get(key)

def for_candidate(scores,index,spots):
    if scores is None:return None
    return {"scope":"FULL_HISTORICAL_OBSERVED_OWNERSHIP_OPPONENT_RANK_CDF",
            "rank_cutoffs":cutoffs(spots,artifact()),
            "historical_conditional_rates":{k:None if a is None else float(a[index]) for k,a in scores.items()},
            "prospective_rank_probability_calibrated":False}

def transport_cutoff(request,objective):
    """Retrospective rank-threshold correction, separate from raw exact modeled rank."""
    if request.get("hero11_match_date","")<="2026-12-29" or not 116511<=request.get("spots",0)<=592912:
        return None
    # Shared first and sole first have exact tie semantics and remain unchanged.
    tier={"top_5":"top5","top_10":"top10","top_100":"top100","top_003_percent":"top003pct",
          "top_1_percent":"top1pct","top_10_percent":"top10pct","top_25_percent":"top25pct",
          "top_50_percent":"top50pct","top_75_percent":"top75pct"}.get(objective)
    if tier is None:return None
    model=artifact();m=model.get("field_rank_transport",{}).get(tier)
    if not m or not m.get("eligible"):return None
    k=cutoffs(request["spots"],model)[tier]
    adjusted=min(request["spots"],max(1,round(k*math.exp(m["log_rank_ratio"]))))
    return {"objective":objective,"official_cutoff":k,"historical_modeled_equivalent_cutoff":adjusted,
            "source":"HELDOUT_FIXTURE_CONDITIONAL_RANK_TRANSPORT",
            "scope":"OBSERVED_XI_SUPPORT_AND_RECONSTRUCTED_SCORE_ORDER_NOT_PROSPECTIVE",
            "heldout_mae_log_rank":m["corrected_mae_log_rank"],"baseline_mae_log_rank":m["baseline_mae_log_rank"]}

def rank_transports(request):
    names=("top_5","top_10","top_100","top_003_percent","top_1_percent","top_10_percent",
           "top_25_percent","top_50_percent","top_75_percent")
    return {name:result for name in names if (result:=transport_cutoff(request,name)) is not None}

def summary():
    m=artifact()
    keys=("schema","scope","contests","fixtures","clean_rows","reported_members","metrics",
          "through","prospective_rank_probability_calibrated","score_thresholds_available","validation")
    out={k:m[k] for k in keys}
    out["coverage"]=m["clean_rows"]/m["reported_members"]
    out["active_rank_cdf_tiers"]=[k for i,k in enumerate(m["thresholds"]) if m["eligible"][i]]
    replay=m["field_rank_replay"]
    out["field_rank_replay"]={
        "scope":replay["scope"],
        "contests":len(replay["replays"]),
        "usable_contests":sum(x["usable"] for x in replay["replays"]),
        "contests_by_score_source":{source:sum(x.get("score_source")==source and x["usable"] for x in replay["replays"])
            for source in sorted({x.get("score_source","UNAVAILABLE") for x in replay["replays"]})},
        "unqualified_contests":[x["contest"] for x in replay["replays"] if not x["usable"]],
        "prospective_probability_calibrated":False}
    out["field_rank_transport"]={k:{a:b for a,b in v.items() if a!="folds"} for k,v in m["field_rank_transport"].items()}
    out["source_contests"]=[{k:x[k] for k in ("contest","spots","clean_rows","coverage") if k in x} for x in m["sources"]]
    return out
