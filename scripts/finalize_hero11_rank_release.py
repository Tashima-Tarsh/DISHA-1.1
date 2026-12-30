"""Select the best source-bound PDF extraction, audit identity aliases, and
publish immutable rank CDF and score-to-rank replay receipts to S3."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
import shutil
from pathlib import Path
import numpy as np
from reconcile_hero11_rank_aliases import compact, canonicalize
from replay_hero11_opponent_rank import relative_scores, score
from build_hero11_full_rank_calibration import counts

def signatures(rank,roster,names,common):
    remap=np.array([common[compact(str(x))] for x in names],dtype=np.int32)
    z=remap[roster]
    # exact rank and unordered XI, but ordered captain/vice roles.
    out=np.column_stack([rank,z[:,:2],np.sort(z,axis=1)]).astype(np.int32)
    out=np.ascontiguousarray(out)
    return out.view(np.dtype((np.void,out.shape[1]*out.dtype.itemsize))).ravel()

def overlap(f,p):
    common={x:i for i,x in enumerate(sorted({compact(str(x)) for x in list(f["players"])+list(p["players"])}))}
    a,na=np.unique(signatures(f["rank"],f["roster"],f["players"],common),return_counts=True)
    b,nb=np.unique(signatures(p["rank"],p["roster"],p["players"],common),return_counts=True)
    _,ia,ib=np.intersect1d(a,b,return_indices=True)
    return int(np.minimum(na[ia],nb[ib]).sum())

def exact_rank_sequence(rank,spots):
    values,frequency=np.unique(rank,return_counts=True)
    return bool(len(rank)==spots and np.array_equal(values,np.r_[1,1+frequency.cumsum()[:-1]]))

def exact_score_order(rank,roster,names,spots):
    try:
        coef,_=relative_scores(rank,roster,len(names),spots)
    except ValueError:
        return False
    ix=np.argsort(rank,kind="stable")
    dr=np.diff(rank[ix]);dp=np.diff(np.round(score(roster,coef),7)[ix])
    return bool((dp[dr>0]<0).all() and (dp[dr==0]==0).all())

def select_sources(fast,precise,dst):
    dst.mkdir(parents=True,exist_ok=True)
    for fp in sorted(fast.glob("*.npz")):
        if fp.name=="HEA_vs_STR.npz" and (fast/"HEA_vs_STR.joined.npz").exists():continue
        name=fp.stem.removesuffix(".joined")
        pp=precise/(name+".npz")
        base=fp;receipt={"selected":"FAST_RANK_PDF","fast_rows":0}
        with np.load(fp,allow_pickle=False) as f:
            receipt["fast_rows"]=len(f["rank"])
            if fp.stem.endswith(".joined"):receipt["selected"]="EXACT_TEAM_RANK_JOIN"
            elif pp.exists():
                with np.load(pp,allow_pickle=False) as p:
                    matched=overlap(f,p)
                    receipt.update(precise_rows=len(p["rank"]),matching_fast_rows=matched,matching_fast_fraction=matched/len(f["rank"]))
                    complete=exact_rank_sequence(p["rank"],int(p["spots"]))
                    receipt["precise_exact_competition_rank_sequence"]=complete
                    # The fast parser has inconsistent encodings for some names.
                    # Independent exact competition-rank and score-order recovery
                    # may qualify a complete geometry read even if overlap is low.
                    independent=complete and matched<.99*len(f["rank"]) and exact_score_order(
                        p["rank"],p["roster"],p["players"],int(p["spots"]))
                    receipt["precise_independent_score_order"]=bool(independent)
                    if len(p["rank"])>=len(f["rank"]) and (matched>=.99*len(f["rank"]) or independent):
                        base=pp;receipt["selected"]="PRECISE_PDF_GEOMETRY"
                    else:receipt["selected"]="FAST_PDF_PRECISE_OVERLAP_GATE_NOT_MET"
        meta=json.loads(base.with_suffix(".json").read_text())
        with np.load(base,allow_pickle=False) as a:
            rank=a["rank"];spots=int(a["spots"])
            z,players,aliases=canonicalize(rank,a["roster"],a["players"].tolist(),spots)
        totals,hits=counts(rank,z,spots)
        meta.update(extraction_quality=receipt,complete_competition_rank_sequence=exact_rank_sequence(rank,spots),
                    original_player_tokens=meta["unique_player_tokens"],
                    unique_player_tokens=len(players),identity_aliases=aliases)
        np.savez_compressed(dst/f"{name}.npz",rank=rank,roster=z,players=np.array(players),spots=spots,totals=totals,hits=hits)
        (dst/f"{name}.json").write_text(json.dumps(meta))
        print(name,len(rank),spots,receipt["selected"],"aliases",len(aliases),flush=True)

def publish(dst):
    import boto3
    from botocore.exceptions import ClientError
    m=json.loads((dst/"full-rank-calibration.json").read_text())
    r=json.loads((dst/"opponent-replay.json").read_text())
    m["field_rank_replay"]={k:v for k,v in r.items() if k!="transport"}
    m["field_rank_transport"]=r["transport"]
    m["score_thresholds_available"]=any(
        x.get("official_points_threshold") is not None or x.get("anchored_reconstructed_points_threshold") is not None
        for re in r["replays"] for x in re.get("thresholds",{}).values())
    m["fast_parser_provenance"]={"repository_path":"scripts/refit_20contests_ec2.py","deployed_sha256":"473a0df8e48ecd0a4e25d027ca48d17272f68902b583c6e67381366948b368b9","difference":"UTF-8 BOM only"}
    m["source_code_sha256"]={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in
        [Path(__file__),Path(__file__).with_name("replay_hero11_opponent_rank.py"),
         Path(__file__).with_name("build_hero11_full_rank_calibration.py"),
         Path(__file__).with_name("reconcile_hero11_rank_aliases.py"),
         Path(__file__).with_name("parse_hero11_pdfs_v2.py")]}
    raw=json.dumps(m,separators=(",",":"),allow_nan=False).encode()
    (dst/"hero11_full_opponent_rank.json").write_bytes(raw)
    sha=hashlib.sha256(raw).hexdigest();packed=gzip.compress(raw,mtime=0)
    s=boto3.client("s3",region_name="ap-southeast-2")
    key=f"gl_research/actual_contest_calibration/full-opponent-rank/{sha}.json.gz"
    b="disha11-cricket-data-prod"
    try:s.put_object(Bucket=b,Key=key,Body=packed,ContentType="application/gzip",IfNoneMatch="*",Metadata={"sha256":sha})
    except ClientError as exc:
        if exc.response["Error"]["Code"] not in ("PreconditionFailed","412"):raise
    obj=s.get_object(Bucket=b,Key=key)
    assert hashlib.sha256(gzip.decompress(obj["Body"].read())).hexdigest()==sha
    receipt={"key":key,"sha256":sha,"compressed_bytes":len(packed),"version":obj.get("VersionId"),
        "rows":m["clean_rows"],"members":m["reported_members"],"fixtures":m["fixtures"],"contests":m["contests"],
        "eligible_cdf":[k for i,k in enumerate(m["thresholds"]) if m["eligible"][i]],
        "replay_qualified":sum(x["usable"] for x in r["replays"]),
        "eligible_transport":[k for k,v in r["transport"].items() if v["eligible"]],
        "score_thresholds_available":m["score_thresholds_available"]}
    (dst/"release-receipt.json").write_text(json.dumps(receipt))
    print("RANK_RELEASE_RECEIPT",json.dumps(receipt),flush=True)
def main():
    ap=argparse.ArgumentParser();ap.add_argument("--fast",required=True);ap.add_argument("--precise",required=True)
    ap.add_argument("--output",required=True);ap.add_argument("--publish",action="store_true")
    a=ap.parse_args()
    if a.publish:publish(Path(a.output))
    else:select_sources(Path(a.fast),Path(a.precise),Path(a.output))
if __name__=="__main__":main()

