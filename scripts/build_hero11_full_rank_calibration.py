"""Full-population opponent-rank calibration from archived Hero11 ranked XI PDFs.

No case-control sampling. The parser's clean rows are represented by exact
frequency tables, preserving every rank label, ordered C/VC and XI. A held-out
fixture never contributes counts to its own model. All rates describe historical
opponent entries conditional on the realized ownership pool, not future winners.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import math
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np

BUCKET = "disha11-cricket-data-prod"
PREFIX = "gl_research/actual_contest_calibration/"
SCHEMA = "disha.hero11-full-opponent-rank.v1"
THRESHOLDS = {"rank1":1,"top5":5,"top10":10,"top100":100,"top003pct":.0003,
              "top1pct":.01,"top10pct":.10,"top25pct":.25,"top50pct":.50,"top75pct":.75}
C_BINS=[.005,.01,.02,.035,.06,.10,.18,.30]
V_BINS=[.005,.01,.02,.04,.06,.10,.20]
S_BINS=[.35,.45,.50,.55,.60,.65,.75]
DIFF_BINS=[.5,1.5,2.5,3.5,4.5]
DIMS=(len(C_BINS)+1,len(V_BINS)+1,len(S_BINS)+1,len(DIFF_BINS)+1)
CELLS=math.prod(DIMS)

def cutoffs(spots):
    return np.array([min(spots,v if isinstance(v,int) else max(1,math.floor(v*spots))) for v in THRESHOLDS.values()],dtype=np.int64)

def cells(c,v,sel,sub20):
    idx=[np.searchsorted(b,x,side="right") for b,x in zip((C_BINS,V_BINS,S_BINS,DIFF_BINS),(c,v,sel,sub20))]
    return np.ravel_multi_index(idx,DIMS)

def group(name):
    return "SA-W_vs_IND-W_2nd" if name.startswith("SA-W_vs_IND-W_2nd_") else name

def counts(rank, roster, spots):
    n,p=roster.shape[0],int(roster.max())+1
    sel=np.bincount(roster.ravel(),minlength=p)/n
    c=np.bincount(roster[:,0],minlength=p)/n
    v=np.bincount(roster[:,1],minlength=p)/n
    xi_sel=sel[roster]
    cell=cells(c[roster[:,0]],v[roster[:,1]],xi_sel.mean(1),(xi_sel<.20).sum(1))
    totals=np.bincount(cell,minlength=CELLS)
    hits=np.stack([np.bincount(cell[rank<=k],minlength=CELLS) for k in cutoffs(spots)],axis=1)
    return totals,hits

def fit(records):
    # Expected event exposure corrects for differing field sizes. Pooling each
    # cell through its C/VC/selection parent smooths very rare top-rank outcomes.
    n=np.sum([m["totals"] for m in records],axis=0)
    y=np.sum([m["hits"] for m in records],axis=0)
    exposure=np.sum([m["totals"][:,None]*(cutoffs(m["spots"])/m["spots"]) for m in records],axis=0)
    base=np.maximum(1e-9,y.sum(0)/np.maximum(exposure.sum(0),1e-9))
    yp=y.reshape((*DIMS,len(THRESHOLDS))).sum(axis=3)
    ep=exposure.reshape((*DIMS,len(THRESHOLDS))).sum(axis=3)
    # Prior pseudo-events, not sampled teams. Empirical correction is supported
    # by actual counts and tends to the field-wide baseline in sparse cells.
    parent=(yp+4*base)/(ep+4)
    parent=np.repeat(parent[:,:,:,None,:],DIMS[3],axis=3).reshape(CELLS,-1)
    lift=np.clip((y+6*parent)/(exposure+6),.02,100.)
    return lift,n,y,exposure

def predict(lift,spots,eligible=None):
    rate=cutoffs(spots)/spots
    model=np.minimum(1.,lift*rate)
    if eligible is not None:
        model[:,~np.asarray(eligible,dtype=bool)]=rate[~np.asarray(eligible,dtype=bool)]
    order=np.argsort(cutoffs(spots),kind="stable")
    # CDF must be nondecreasing, including ties in absolute/relative thresholds.
    sorted_p=np.maximum.accumulate(model[:,order],axis=1)
    for j in range(1,len(order)):
        if cutoffs(spots)[order[j]]==cutoffs(spots)[order[j-1]]:
            sorted_p[:,j-1]=sorted_p[:,j]
    model[:,order]=sorted_p
    return model

# Hyperparameters are selected inside each held-out fixture's training cohort.
# Broad rank bands can use a heavily shrunk profile or the uniform baseline if
# observed ownership alone carries no generalizable ranking information.
VARIANTS=(("uniform",0.),("full",.1),("full",.25),("full",.5),("full",1.),
          ("cvc",.15),("cvc",.4),("cvc",.8),("selection",.15),("selection",.4),
          ("selection",.8),("cap_selection",.15),("cap_selection",.4),("cap_selection",.8))

def variant_models(records):
    full,n,y,e=fit(records)
    base=np.maximum(1e-9,y.sum(0)/np.maximum(e.sum(0),1e-9))
    shape=(*DIMS,len(THRESHOLDS))
    y0=y.reshape(shape);e0=e.reshape(shape)
    profiles={"full":full}
    for name,axes in {"cvc":(2,3),"selection":(0,1),"cap_selection":(1,3)}.items():
        yy=y0.sum(axis=axes,keepdims=True)
        ee=e0.sum(axis=axes,keepdims=True)
        ratio=np.clip((yy+12*base)/(ee+12),.02,100.)
        profiles[name]=np.broadcast_to(ratio,shape).reshape(CELLS,-1)
    return np.stack([np.ones_like(full) if name=="uniform" else 1+alpha*(profiles[name]-1)
                     for name,alpha in VARIANTS])

def fold_loss(train, test):
    models=variant_models(train)
    scores=np.zeros((len(VARIANTS),len(THRESHOLDS)))
    briers=np.zeros_like(scores)
    for m in test:
        baseline=cutoffs(m["spots"])/m["spots"]
        probs=np.clip(models*baseline,1e-15,1-1e-15)
        n=m["totals"][:,None];y=m["hits"]
        scores-=np.sum(y*np.log(probs)+(n-y)*np.log1p(-probs),axis=1)
        briers+=np.sum(y*(1-probs)**2+(n-y)*probs**2,axis=1)
    return scores,briers

def choose_variants(records):
    groups=sorted({group(m["contest"]) for m in records})
    if len(groups)<2:return np.zeros(len(THRESHOLDS),dtype=int)
    loss=np.zeros((len(VARIANTS),len(THRESHOLDS)));br=np.zeros_like(loss)
    for g in groups:
        tr=[m for m in records if group(m["contest"])!=g]
        te=[m for m in records if group(m["contest"])==g]
        l,b=fold_loss(tr,te);loss+=l;br+=b
    # No candidate is promoted when it worsens Brier or log loss.
    allowed=(br<=br[0]+1e-12)
    return np.argmin(np.where(allowed,loss,np.inf),axis=0)

def selected_lift(records):
    variants=choose_variants(records)
    models=variant_models(records)
    result=models[variants,:,np.arange(len(THRESHOLDS))].T
    return result,variants

def evaluate(records):
    groups=sorted({group(m["contest"]) for m in records})
    if len(groups)<2: raise ValueError("At least two fixture groups required")
    folds=[]
    eps=1e-15
    for g in groups:
        train=[m for m in records if group(m["contest"])!=g]
        lift,variants=selected_lift(train)
        for m in records:
            if group(m["contest"])!=g: continue
            n=m["totals"][:,None]; y=m["hits"]; spots=m["spots"]
            baseline=cutoffs(spots)/spots
            pr=np.clip(predict(lift,spots),eps,1-eps)
            b=np.clip(baseline,eps,1-eps)
            loss=lambda p: -(y*np.log(p)+(n-y)*np.log1p(-p)).sum(0)
            brier=lambda p: (y*(1-p)**2+(n-y)*p**2).sum(0)
            folds.append({"contest":m["contest"],"fixture":g,"rows":int(n.sum()),
                "variants":[list(VARIANTS[i]) for i in variants],
                "positive":y.sum(0).tolist(),"predicted":(pr*n).sum(0).tolist(),"baseline":(b*n).sum(0).tolist(),
                "logloss_sum":loss(pr).tolist(),"baseline_logloss_sum":loss(b).tolist(),
                "brier_sum":brier(pr).tolist(),"baseline_brier_sum":brier(b).tolist()})
    rows=sum(f["rows"] for f in folds)
    sums={k:np.sum([f[k] for f in folds],axis=0) for k in ("positive","predicted","baseline","logloss_sum","baseline_logloss_sum","brier_sum","baseline_brier_sum")}
    metrics={}
    for i,key in enumerate(THRESHOLDS):
        s={k:float(v[i]) for k,v in sums.items()}
        metrics[key]={"observed":int(s["positive"]),"predicted":s["predicted"],"baseline_expected":s["baseline"],
            "log_loss":s["logloss_sum"]/rows,"baseline_log_loss":s["baseline_logloss_sum"]/rows,
            "brier":s["brier_sum"]/rows,"baseline_brier":s["baseline_brier_sum"]/rows,
            "eligible":bool(s["logloss_sum"]<s["baseline_logloss_sum"] and s["brier_sum"]<=s["baseline_brier_sum"])}
    return folds,metrics

def parse_one(item):
    # Reuse the already audited raw-PDF parser on the EC2 training host.
    # The complete rank/XI rows, not its prior 2,000-row samples, are consumed.
    import boto3
    import importlib.util
    import os
    contest,keys,parser_path,work=item
    spec=importlib.util.spec_from_file_location("hero11_raw",parser_path)
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    s=boto3.client("s3",region_name="ap-southeast-2")
    r=[];spots=0;src=[];pages=0
    for i,key in enumerate(keys):
        local=Path(work)/f"{contest}-{i}.pdf"
        s.download_file(BUCKET,PREFIX+key,str(local))
        digest=hashlib.file_digest(local.open("rb"),"sha256").hexdigest()
        raw,reported,pn=mod._parse_single_pdf(str(local))
        h=s.head_object(Bucket=BUCKET,Key=PREFIX+key)
        src.append({"key":PREFIX+key,"sha256":digest,"s3_version":h.get("VersionId"),"rows":len(raw),"bytes":h["ContentLength"]})
        r.extend(raw);spots=max(spots,reported);pages+=pn
        local.unlink()
    if not spots or not r: raise ValueError(f"{contest}: missing member count or rank rows")
    names={}
    indices=[];rank=[]
    import unicodedata
    def canonical(x): return " ".join(unicodedata.normalize("NFKC",x).replace("’","'").casefold().split())
    for place,players in r:
        normalized=[canonical(x) for x in players]
        if len(normalized)!=11 or len(set(normalized))!=11 or not all(normalized) or not 1<=place<=spots:
            continue
        rank.append(place)
        indices.append([names.setdefault(x,len(names)) for x in normalized])
    roster=np.asarray(indices,dtype=np.int16);rank=np.asarray(rank,dtype=np.int32)
    if len(rank)>spots or len(rank)<spots*.97: raise ValueError(f"{contest}: unusable coverage {len(rank)}/{spots}")
    totals,hits=counts(rank,roster,spots)
    # All exact parsed rows stored privately for rank replay. No user identities.
    out=Path(work)/f"{contest}.npz"
    np.savez_compressed(out,rank=rank,roster=roster,players=np.array(list(names)),spots=spots,totals=totals,hits=hits)
    # Rank exports are ranked XI lists, not numeric player-score exports.
    m={"contest":contest,"spots":spots,"parsed_rows":len(r),"clean_rows":len(rank),"unique_player_tokens":len(names),
       "coverage":len(rank)/spots,"pages":pages,"min_rank":int(rank.min()),"max_rank":int(rank.max()),
       "rank1_rows":int((rank==1).sum()),"top10_rows":int((rank<=10).sum()),"sources":src}
    (Path(work)/f"{contest}.json").write_text(json.dumps(m))
    print(f"{contest}: {len(rank):,}/{spots:,} clean ranked XI rows, rank1={m['rank1_rows']}, top10={m['top10_rows']}",flush=True)
    return m

def main():
    import importlib.util
    ap=argparse.ArgumentParser()
    ap.add_argument("--parser",required=True);ap.add_argument("--work",required=True);ap.add_argument("--workers",type=int,default=2)
    args=ap.parse_args(); w=Path(args.work);w.mkdir(parents=True,exist_ok=True)
    spec=importlib.util.spec_from_file_location("hero11_raw",args.parser);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    tasks=[(name,keys,args.parser,str(w)) for name,keys in mod.MATCH_FILES.items()]
    missing=[t for t in tasks if not (w/f"{t[0]}.npz").exists() or not (w/f"{t[0]}.json").exists()]
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(parse_one,missing))
    records=[];sources=[]
    for name,_,_,_ in tasks:
        stem=name+".joined" if (w/f"{name}.joined.npz").is_file() else name
        with np.load(w/f"{stem}.npz",allow_pickle=False) as a:
            records.append({"contest":name,"spots":int(a["spots"]),"totals":a["totals"],"hits":a["hits"]})
        sources.append(json.loads((w/f"{stem}.json").read_text()))
    folds,metrics=evaluate(records);_,n,y,e=fit(records);lift,selected=selected_lift(records)
    active=[bool(m["eligible"] and selected[i]!=0) for i,m in enumerate(metrics.values())]
    artifact={"schema":SCHEMA,"through":"2026-12-29","contests":len(records),"fixtures":len(set(group(m["contest"]) for m in records)),
              "clean_rows":int(n.sum()),"reported_members":sum(m["spots"] for m in records),"scope":"HISTORICAL_OBSERVED_OWNERSHIP_RANK_CDF",
              "thresholds":THRESHOLDS,"bins":[C_BINS,V_BINS,S_BINS,DIFF_BINS],"dims":DIMS,"metrics":metrics,
              "eligible":active,"selected_variants":[list(VARIANTS[i]) for i in selected],"validation":"NESTED_LEAVE_ONE_FIXTURE_OUT", "lift":np.round(lift,7).tolist(),"cell_counts":n.tolist(),"sources":sources,"folds":folds,
              "prospective_rank_probability_calibrated":False,"score_thresholds_available":False}
    (w/"full-rank-calibration.json").write_text(json.dumps(artifact,separators=(",",":")))
    print(json.dumps({k:v for k,v in artifact.items() if k not in ("lift","cell_counts","sources","folds")},indent=2))
if __name__=="__main__":main()

