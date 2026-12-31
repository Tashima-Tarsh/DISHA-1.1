"""Bounded AWS EC2 matchday execution; preserve all joint samples and immutable reports."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from gl_engine.intelligence.bbl_live_research import decode
from gl_engine.intelligence.bbl_matchday import decode_context,simulate_batch,summarize,validate,matchday_prior

def main():
    p=argparse.ArgumentParser()
    for k in ("prior","context","request","output"):p.add_argument("--"+k,required=True)
    p.add_argument("--batch-size",type=int,default=512)
    a=p.parse_args();req=json.loads(Path(a.request).read_bytes());d=decode(Path(a.prior).read_bytes());c=decode_context(Path(a.context).read_bytes())
    validate(req,c)
    d=matchday_prior(d,req["fixture"]["match_date"])
    if not 24<=a.batch_size<=2048:raise ValueError("Batch size 24-2048")
    root=Path(a.output);root.mkdir(exist_ok=False,parents=True);batches=[]
    count=req["simulations"];seeds=np.random.SeedSequence(req["seed"]).spawn((count+a.batch_size-1)//a.batch_size)
    for offset,seq in zip(range(0,count,a.batch_size),seeds):
        n=min(a.batch_size,count-offset);seed=int(seq.generate_state(1)[0]);r=simulate_batch(d,c,req,n,seed);batches.append(r)
        print(json.dumps({"completed":offset+n,"audited_innings":2*(offset+n),"batch_seed":seed}),flush=True)
    report,x=summarize(d,c,req,batches)
    np.savez_compressed(root/"joint_samples.npz",samples=x,player_ids=np.array(report["player_ids"]))
    report["joint_sample_sha256"]=hashlib.sha256((root/"joint_samples.npz").read_bytes()).hexdigest()
    report["request_sha256"]=hashlib.sha256(Path(a.request).read_bytes()).hexdigest()
    with (root/"report.json").open("x") as f:json.dump(report,f,indent=2,allow_nan=False)
    print(json.dumps({"status":report["status"],"simulations":count,"gl_status":report["gl"]["status"],"joint_sample_sha256":report["joint_sample_sha256"]}))
if __name__=="__main__":main()
