"""Replay ranked Hero11 fields on official/recovered ordering and model opponent CDF.

Rank-only archives can determine a relative linear score vector via equal-rank
constraints. That scale is NOT fantasy points; numeric thresholds are returned
only when separately captured official player points reproduce the rank order.
The generated opponent replay conditions on observed XI support and ownership;
it isolates field composition error, not match-performance prediction error.
"""
from __future__ import annotations
import argparse
import csv
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import numpy as np
from scipy.special import ndtri
from build_hero11_full_rank_calibration import BUCKET,PREFIX,THRESHOLDS,cutoffs,counts,group

def normalize(s):
    import unicodedata
    return " ".join(unicodedata.normalize("NFKC",s).replace("’","'").casefold().split())

def joined_input(work):
    import boto3
    s=boto3.client("s3",region_name="ap-southeast-2")
    base=PREFIX+"hero11/2026-12-28-hea-vs-str/8467200-49-210941/"
    receipt=json.loads(s.get_object(Bucket=BUCKET,Key=PREFIX+"postmatch-2026-12-28-hea-vs-str.json")["Body"].read())
    obj=s.get_object(Bucket=BUCKET,Key=base+"locked-ranked.csv.gz")
    raw=obj["Body"].read()
    digest=hashlib.sha256(raw).hexdigest()
    assert digest==receipt["files"]["locked-ranked.csv.gz"]["sha256"]
    assert receipt["matched_lineups"]==receipt["entries"] and receipt["unmatched"]==0
    links=[]
    for key in ("HEA_vs_STR_team_1.pdf","HEA_vs_STR_rank_1.pdf"):
        h=s.head_object(Bucket=BUCKET,Key=base+key)
        assert h["ContentLength"]==receipt["files"][key]["size"]
        links.append({"key":base+key,"sha256":receipt["files"][key]["sha256"],"s3_version":h.get("VersionId"),"bytes":h["ContentLength"]})
    links.append({"key":base+"locked-ranked.csv.gz","sha256":digest,"s3_version":obj.get("VersionId"),"bytes":len(raw),"rows":receipt["entries"]})
    names={};records=[];rank=[];locks=set()
    for row in csv.DictReader(io.TextIOWrapper(gzip.GzipFile(fileobj=io.BytesIO(raw)),encoding="utf-8")):
        players=[normalize(row[k]) for k in ["captain","vice_captain"]+[f"player_{i}" for i in range(3,12)]]
        assert all(players) and len(set(players))==11
        rank.append(int(row["rank"]));records.append([names.setdefault(x,len(names)) for x in players]);locks.add(int(row["lock_no"]))
    n=receipt["entries"]
    assert len(rank)==len(locks)==n and min(locks)==1 and max(locks)==n
    r=np.asarray(rank,dtype=np.int32);z=np.asarray(records,dtype=np.int16)
    t,h=counts(r,z,n)
    np.savez_compressed(work/"HEA_vs_STR.joined.npz",rank=r,roster=z,players=np.array(list(names)),spots=n,totals=t,hits=h)
    m={"contest":"HEA_vs_STR","spots":n,"parsed_rows":n,"clean_rows":n,"unique_player_tokens":len(names),
       "coverage":1.,"min_rank":int(r.min()),"max_rank":int(r.max()),"rank1_rows":int((r==1).sum()),"top10_rows":int((r<=10).sum()),
       "sources":links,"reconciliation":"EXACT_LOCKED_TEAM_RANK_JOIN","matched_lineups":n,"unmatched":0}
    (work/"HEA_vs_STR.joined.json").write_text(json.dumps(m))
    print("Exact paired Team + Rank PDF reconciliation:",n,flush=True)

def design(roster,p):
    rows=np.arange(len(roster))
    x=np.zeros((len(roster),p),dtype=np.int8)
    x[rows[:,None],roster]=2
    x[rows,roster[:,0]]=4
    x[rows,roster[:,1]]=3
    return x

def relative_scores(rank,roster,p,spots):
    order=np.argsort(rank,kind="stable")
    rank=rank[order]; roster=roster[order]
    x=design(roster,p)
    q=ndtri(np.clip(1-(rank-.5)/spots,1e-6,1-1e-6))
    a=np.zeros((p,p));b=np.zeros(p);g=np.zeros((p,p));n_ties=0
    for start in range(0,len(x),40000):
        end=min(len(x),start+40000)
        block=x[start:end].astype(float)
        a+=block.T@block;b+=block.T@q[start:end]
        left=max(1,start)
        same=rank[left:end]==rank[left-1:end-1]
        delta=(x[left:end][same]-x[left-1:end-1][same]).astype(float)
        if len(delta):g+=delta.T@delta;n_ties+=len(delta)
    eig,vec=np.linalg.eigh(g)
    kernel=vec[:,eig<=max(1e-8,float(eig[-1])*1e-10)]
    if kernel.shape[1]>=2:
        coef=kernel@np.linalg.lstsq(kernel.T@a@kernel,kernel.T@b,rcond=1e-10)[0]
    else:
        coef=np.linalg.lstsq(a+500*g+np.eye(p)*.001,b,rcond=1e-11)[0]
    coef-=coef.mean()
    scale=np.linalg.norm(coef)
    if scale<=1e-10: raise ValueError("No nonconstant recovered ordering")
    coef/=scale
    return coef,{"tie_constraints":n_ties,"tie_nullspace_dimension":int(kernel.shape[1])}

def official_points(contest,players):
    import boto3
    s=boto3.client("s3",region_name="ap-southeast-2")
    if contest=="HUR_vs_STA":
        key=PREFIX+"postmatch-2026-12-29-hur-vs-sta.json"
        obj=s.get_object(Bucket=BUCKET,Key=key);raw=obj["Body"].read()
        points={normalize(x["name"]):float(x["pts"]) for x in json.loads(raw)["actual_players_final_ownership"]}
    elif contest.startswith("SA-W_vs_IND-W_2nd_"):
        key=PREFIX+"postmatch-2026-12-29-sa-w-vs-ind-w-final.json"
        obj=s.get_object(Bucket=BUCKET,Key=key);raw=obj["Body"].read()
        points={normalize(n):float(x["pts"]) for n,x in json.loads(raw)["hero11_match_stats"].items()}
    else:return None,None
    def resolver(x):
        if x in points:return points[x]
        aliases={"renuka singh":"renuka singh thakur","billy james stanla ke":"billy stanlake","nathan trevor elli s":"nathan ellis"}
        if aliases.get(x) in points:return points[aliases[x]]
        # Only an unambiguous first-initial/surname or unambiguous surname
        # match is accepted. Unknown names are not assigned zero.
        parts=x.split();hits=[]
        for n,v in points.items():
            tokens=n.split()
            if parts and parts[-1]==tokens[-1] and (len(parts)==1 or parts[0][0]==tokens[0][0]):
                hits.append(v)
        return hits[0] if len(hits)==1 else None
    vals=[resolver(x) for x in players]
    src={"key":key,"sha256":hashlib.sha256(raw).hexdigest(),"s3_version":obj.get("VersionId"),
         "mapped_player_tokens":sum(v is not None for v in vals),"total_player_tokens":len(vals),
         "unmapped_tokens":[x for x,v in zip(players,vals) if v is None]}
    return np.asarray(vals,float)/2,src

def score(roster,coef):
    return 2*coef[roster].sum(1)+2*coef[roster[:,0]]+coef[roster[:,1]]

def opponent_sample(roster, spots, seed, sampling_support=None):
    # Condition on observed distinct XI support (credits and sides are absent
    # from many archived rank exports). Fit marginal selection and ordered C/VC
    # on that support using the same raking and C/VC balancing approach as live.
    from numpy.random import default_rng
    rng=default_rng(seed);p=int(roster.max())+1;n=len(roster)
    s=np.bincount(roster.ravel(),minlength=p)/n
    ct=np.bincount(roster[:,0],minlength=p)/n
    vt=np.bincount(roster[:,1],minlength=p)/n
    xis=np.unique(np.sort(roster,axis=1),axis=0) if sampling_support is None else sampling_support
    prob=np.clip(s,1e-4,1-1e-4);logit=np.log(prob/(1-prob))
    logw=logit[xis].sum(1);w=np.exp(logw-logw.max());w/=w.sum()
    delta=np.zeros(p);best=math.inf;shift=delta.copy()
    for _ in range(8):
        ww=w*np.exp(delta[xis].sum(1));ww/=ww.sum()
        obs=np.bincount(xis.ravel(),weights=np.repeat(ww,11),minlength=p)
        err=np.abs(obs-s).mean()
        if err<best:best=err;shift=delta.copy()
        delta+=.65*np.clip((s-obs)/np.maximum(.025,obs*(1-obs)),-1,1)
    w*=np.exp(shift[xis].sum(1));w/=w.sum()
    pilot=xis[rng.choice(len(xis),size=8192,p=w)]
    c=ct/np.maximum(s,1e-5);v=vt/np.maximum(s,1e-5)
    best=math.inf;selected=(c.copy(),v.copy())
    for _ in range(6):
        cw=c[pilot];vw=v[pilot]
        cw=np.where(vw.sum(1,keepdims=True)-vw>0,cw,0)
        cw/=np.maximum(cw.sum(1,keepdims=True),1e-15)
        vp=np.zeros_like(cw)
        for j in range(11):
            vv=vw.copy();vv[:,j]=0
            vp+=cw[:,j,None]*vv/np.maximum(vv.sum(1,keepdims=True),1e-15)
        pc=np.bincount(pilot.ravel(),weights=cw.ravel(),minlength=p)/len(pilot)
        pv=np.bincount(pilot.ravel(),weights=vp.ravel(),minlength=p)/len(pilot)
        err=np.abs(pc-ct).sum()+np.abs(pv-vt).sum()
        if err<best:best=err;selected=(c.copy(),v.copy())
        c*=np.clip(ct/np.maximum(pc,1e-8),.33,3.)**.8
        v*=np.clip(vt/np.maximum(pv,1e-8),.33,3.)**.8
    c,v=selected
    z=xis[rng.choice(len(xis),size=spots-1,p=w)]
    cw=c[z];vw=v[z]
    cw=np.where(vw.sum(1,keepdims=True)-vw>0,cw,0)
    def pick(weights):
        cum=np.cumsum(weights,axis=1)
        if (cum[:,-1]<=0).any():raise ValueError("No supported ordered C/VC")
        return (cum<=rng.random(len(weights))[:,None]*cum[:,-1,None]).sum(1).clip(0,10)
    ci=pick(cw);vw[np.arange(len(z)),ci]=0;vi=pick(vw)
    cap=z[np.arange(len(z)),ci];vice=z[np.arange(len(z)),vi]
    return z,cap,vice,{"observed_xi_support":len(xis),"selection_mae_pp":float(np.abs(np.bincount(z.ravel(),minlength=p)/len(z)-s).mean()*100),
        "c_mae_pp":float(np.abs(np.bincount(cap,minlength=p)/len(z)-ct).mean()*100),
        "vc_mae_pp":float(np.abs(np.bincount(vice,minlength=p)/len(z)-vt).mean()*100)}

def replay(contest,rank,roster,players,spots):
    coef,receipt=official_points(contest,players)
    if coef is None or not np.isfinite(coef).all():
        actual=coef
        coef,fit=relative_scores(rank,roster,len(players),spots);source="RECOVERED_RELATIVE_RANK_SCORE"
        if actual is not None and np.isfinite(actual).sum()>=8:
            known=np.isfinite(actual)
            # Equal-rank constraints identify relative scores up to an affine
            # transform. Anchor with independent captured player points only
            # if every mapped point agrees with a common scale and offset.
            a,b=np.linalg.lstsq(np.column_stack([coef[known],np.ones(known.sum())]),actual[known],rcond=None)[0]
            predicted=a*coef+b
            max_error=float(np.max(np.abs(predicted[known]-actual[known]))*2)
            fit["point_anchor_players"]=int(known.sum())
            fit["point_anchor_max_error"]=max_error
            if a>0 and max_error<=.125:
                coef=np.round(predicted*4)/4
                source="RANK_RECOVERED_SCORE_ANCHORED_TO_CAPTURED_POINTS"
    else:fit={};source="CAPTURED_PLAYER_FANTASY_POINTS"
    pts=score(roster,coef)
    if source=="RECOVERED_RELATIVE_RANK_SCORE":pts=np.round(pts,7)
    order=np.argsort(rank,kind="stable");delta=np.diff(pts[order]);dr=np.diff(rank[order])
    violation=float((delta[dr>0]>=0).mean()) if (dr>0).any() else 1.
    tie_error=float((np.abs(delta[dr==0])>1e-7).mean()) if (dr==0).any() else 0.
    # Require a reconstructed ordering that really agrees with archived ranks.
    valid=violation<=.001 and tie_error<=.001
    out={"contest":contest,"fixture":group(contest),"rows":len(rank),"spots":spots,"score_source":source,
         "point_source":receipt,"relative_score_fit":fit,"rank_order_violation_rate":violation,
         "equal_rank_score_violation_rate":tie_error,"usable":valid,"thresholds":{}}
    if not valid:return out
    z,c,v,diag=opponent_sample(roster,spots,20261230)
    preds=2*coef[z].sum(1)+2*coef[c]+coef[v]
    if source=="RECOVERED_RELATIVE_RANK_SCORE":preds=np.round(preds,7)
    sorted_field=np.sort(preds)
    simulated=1+len(sorted_field)-np.searchsorted(sorted_field,pts,side="right")
    out["field"]=diag
    out["rank_percentile_mae"]=float(np.mean(abs(simulated-rank))/spots)
    for key,k in zip(THRESHOLDS,cutoffs(spots)):
        event=rank<=k
        if not event.any():continue
        threshold=float(pts[event].min())
        modeled_rank=1+len(sorted_field)-np.searchsorted(sorted_field,threshold,side="right")
        # Exact empirical cutoff score and equivalent modeled rank are evaluated
        # by comparing all observed entries, including ties, not just winners.
        out["thresholds"][key]={"official_rank_cutoff":int(k),"observed_qualifying":int(event.sum()),
            "official_points_threshold":threshold if source=="CAPTURED_PLAYER_FANTASY_POINTS" else None,
            "anchored_reconstructed_points_threshold":threshold if source=="RANK_RECOVERED_SCORE_ANCHORED_TO_CAPTURED_POINTS" else None,
            "relative_score_threshold":threshold if source=="RECOVERED_RELATIVE_RANK_SCORE" else None,
            "modeled_equivalent_cutoff":int(modeled_rank),"log_rank_ratio":math.log(modeled_rank/k),
            "baseline_predicted_positive":int((simulated<=k).sum())}
    return out

TRANSPORT_VARIANTS=[("zero",0.)]+[(kind,alpha) for kind in ("median","mean") for alpha in (.15,.35,.65,1.)]
def ratio(rows,tier,variant):
    vals=[m["thresholds"][tier]["log_rank_ratio"] for m in rows]
    kind,alpha=variant
    if not vals or kind=="zero":return 0.
    return float(alpha*(np.median(vals) if kind=="median" else np.mean(vals)))
def select_transport(rows,tier):
    group_ids=sorted(set(m["fixture"] for m in rows))
    if len(group_ids)<2:return TRANSPORT_VARIANTS[0]
    losses=[]
    for variant in TRANSPORT_VARIANTS:
        errors=[]
        for g in group_ids:
            train=[m for m in rows if m["fixture"]!=g];test=[m for m in rows if m["fixture"]==g]
            p=ratio(train,tier,variant)
            errors.extend(abs(m["thresholds"][tier]["log_rank_ratio"]-p) for m in test)
        losses.append(float(np.mean(errors)))
    return TRANSPORT_VARIANTS[int(np.argmin(losses))]
def train_transport(replays):
    usable=[m for m in replays if m["usable"]]
    metrics={}
    for tier in THRESHOLDS:
        valid=[m for m in usable if tier in m["thresholds"]]
        folds=[]
        for m in valid:
            other=[z for z in valid if z["fixture"]!=m["fixture"]]
            if not other:continue
            choice=select_transport(other,tier)
            true=m["thresholds"][tier]["log_rank_ratio"];estimate=ratio(other,tier,choice)
            folds.append({"contest":m["contest"],"fixture":m["fixture"],"variant":choice,
                          "uncorrected_abs_log_rank_error":abs(true),"corrected_abs_log_rank_error":abs(true-estimate)})
        if folds:
            a=float(np.mean([f["uncorrected_abs_log_rank_error"] for f in folds]));b=float(np.mean([f["corrected_abs_log_rank_error"] for f in folds]))
            variant=select_transport(valid,tier);coef=ratio(valid,tier,variant)
            metrics[tier]={"fixtures":len(set(f["fixture"] for f in folds)),"baseline_mae_log_rank":a,"corrected_mae_log_rank":b,
                "log_rank_ratio":coef,"selected_variant":variant,"validation":"NESTED_LEAVE_ONE_FIXTURE_OUT",
                "eligible":len(set(f["fixture"] for f in folds))>=5 and b<a and variant[0]!="zero","folds":folds}
    return metrics

def main():
    ap=argparse.ArgumentParser();ap.add_argument("--work",required=True);ap.add_argument("--joined-only",action="store_true")
    args=ap.parse_args();work=Path(args.work)
    canonical_hea = (work/"HEA_vs_STR.json").exists() and json.loads((work/"HEA_vs_STR.json").read_text()).get("extraction_quality", {}).get("selected") == "EXACT_TEAM_RANK_JOIN"
    if not canonical_hea and not (work/"HEA_vs_STR.joined.npz").exists():joined_input(work)
    if args.joined_only:return
    replays=[]
    for path in sorted(work.glob("*.npz")):
        if path.name=="HEA_vs_STR.npz" and (work/"HEA_vs_STR.joined.npz").exists():continue
        name=path.stem.removesuffix(".joined")
        with np.load(path,allow_pickle=False) as a:
            try:r=replay(name,a["rank"],a["roster"],a["players"].tolist(),int(a["spots"]))
            except Exception as exc:r={"contest":name,"fixture":group(name),"usable":False,"error":str(exc)}
        replays.append(r)
        print(name,r.get("score_source"),r.get("usable"),r.get("rank_order_violation_rate"),flush=True)
    result={"scope":"RETROSPECTIVE_CONDITIONAL_FIELD_REPLAY_OBSERVED_XI_SUPPORT",
            "replays":replays,"transport":train_transport(replays),"prospective_probability_calibrated":False}
    (work/"opponent-replay.json").write_text(json.dumps(result,separators=(",",":")))
    print("REPLAY_SUMMARY",json.dumps({"contests":len(replays),"usable":sum(r["usable"] for r in replays),
         "eligible_transport":[k for k,v in result["transport"].items() if v["eligible"]]}))
if __name__=="__main__":main()

