"""Train and serve preregistered delivery-event specialists from Cricsheet scorecards."""
import argparse
import collections
import hashlib
import json
import pathlib
import zipfile
import joblib
import numpy as np
import pandas as pd
import torch
from torch import nn
from scipy.optimize import minimize, minimize_scalar
from scipy.special import softmax

CLASSES = ("0","1","2","3","4","6","WICKET","WIDE","NO_BALL")
N = len(CLASSES)
H = 5
K = 4
FIT_END = "2023-12-31"
CAL_END = "2024-12-31"
DATA_END = "2026-12-10"
SEED = 1729
MODELS = ("mlp","gru","transformer","graph")

def sha(path):
    with open(path,"rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def phase(over, fmt):
    return (0 if over < 6 else 1 if over < 15 else 2) if fmt == "t20" else (0 if over < 10 else 1 if over < 40 else 2)

def event(delivery):
    runs=delivery["runs"]
    r,e,total=(runs[k] for k in ("batter","extras","total"))
    if any(type(x) is not int or x<0 for x in (r,e,total)) or r+e!=total:
        raise ValueError("invalid runs")
    extras,wickets=delivery.get("extras",{}),delivery.get("wickets",[])
    if wickets:
        if len(wickets)==1 and total==0 and not extras and wickets[0]["kind"] in {"bowled","caught","caught and bowled","lbw","stumped","hit wicket"} and wickets[0]["player_out"]==delivery["batter"]:
            return "WICKET"
        return None
    if r==0 and e==1:
        if extras=={"wides":1}: return "WIDE"
        if extras=={"noballs":1}: return "NO_BALL"
    if not extras and not e and str(r) in CLASSES[:6] and not runs.get("non_boundary",False):
        return str(r)
    return None

def read_archive(path, fmt, gender):
    rows = []
    excluded = collections.Counter()
    matches = set()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(archive.namelist()):
            if not name.endswith(".json"): continue
            d = json.loads(archive.read(name))
            info = d["info"]
            if (info.get("gender") != gender or info.get("match_type") not in (("T20","IT20") if fmt=="t20" else ("ODI",)) or info.get("overs")!=(20 if fmt=="t20" else 50) or info.get("balls_per_over")!=6 or info.get("outcome",{}).get("method")):
                excluded["format_or_gender"] += 1
                continue
            if not info.get("dates") or len(info["dates"]) != 1:
                excluded["non_single_day"] += 1
                continue
            day = info["dates"][0]
            created = d.get("meta",{}).get("created")
            if not created:
                excluded["missing_publication_date"] += 1
                continue
            available=max(day,created)
            if available > DATA_END: continue
            if day<=FIT_END<available or day<=CAL_END<available:
                excluded["publication_crosses_split"] += 1
                continue
            mid = pathlib.Path(name).stem
            if mid in matches: raise ValueError("duplicate match " + mid)
            matches.add(mid)
            ids = info["registry"]["people"]
            for inning, innings in enumerate(d["innings"][:2]):
                if innings.get("super_over"): continue
                free_hit=False
                for over in innings["overs"]:
                    p = phase(over["over"],fmt)
                    for delivery in over["deliveries"]:
                        e = event(delivery)
                        prior_free_hit=free_hit
                        extras=delivery.get("extras",{})
                        free_hit="noballs" in extras or (free_hit and "wides" in extras)
                        if prior_free_hit:
                            excluded["free_hit_deliveries"] += 1
                            continue
                        if e not in CLASSES:
                            excluded["unrepresented_event"] += 1
                            continue
                        rows.append((day,available,mid,ids[delivery["batter"]],ids[delivery["bowler"]],inning,p,CLASSES.index(e)))
    df = pd.DataFrame(rows,columns=["day","available","match","bat","bowl","inning","phase","y"]).sort_values(["day","match"],kind="stable").reset_index(drop=True)
    print("SOURCE",fmt,gender,len(df),df.day.min(),df.day.max(),len(matches),dict(excluded),flush=True)
    return df,dict(excluded)

def role_history(df,role,opponent,vocab):
    # The observation timeline is indexed by publication date, not match date.
    # All predictions on a match day see only earlier published scorecards.
    counts=df.groupby([role,"available","y"],sort=True).size().unstack(fill_value=0).reindex(columns=range(N),fill_value=0)
    edges=df.groupby([role,"available",opponent],sort=True).size()
    groups=collections.defaultdict(list)
    for (player,day,other),count in edges.items(): groups[(player,day)].append((other,int(count)))
    query=df[[role,"day"]].drop_duplicates().sort_values([role,"day"]).reset_index(drop=True)
    histories=np.zeros((len(query),H,N+1),np.float32)
    neighbors=np.zeros((len(query),K),np.int64)
    observed=collections.defaultdict(list)
    for (player,day),cnt in zip(counts.index,counts.to_numpy()):
        observed[player].append((day,cnt,groups[(player,day)]))
    latest={}
    for player,sub in query.groupby(role,sort=False):
        sequence=collections.deque(maxlen=H)
        graph=collections.Counter()
        timeline=iter(observed[player])
        pending=next(timeline,None)
        def update(item):
            _,cnt,edges=item
            total=cnt.sum()
            sequence.append(np.r_[cnt/total,np.log1p(total)/8].astype(np.float32))
            graph.update(dict(edges))
        for i,day in zip(sub.index,sub.day):
            while pending is not None and pending[0]<day:
                update(pending); pending=next(timeline,None)
            if sequence: histories[i,-len(sequence):]=list(sequence)
            prior=[vocab[o] for o,_ in sorted(graph.items(),key=lambda x:(-x[1],x[0])) if o in vocab][:K]
            neighbors[i,:len(prior)]=prior
        while pending is not None:
            update(pending); pending=next(timeline,None)
        latest[player]=(list(sequence),[(o,int(c)) for o,c in graph.most_common()])
    idx=pd.MultiIndex.from_frame(query).get_indexer(pd.MultiIndex.from_frame(df[[role,"day"]]))
    assert (idx>=0).all()
    return histories,neighbors,idx,latest

class Specialist(nn.Module):
    def __init__(self,kind,vocab_size):
        super().__init__()
        self.kind=kind
        if kind=="gru":
            self.seq=nn.GRU(N+1,16,batch_first=True)
            width=32
        elif kind=="transformer":
            self.proj=nn.Linear(N+1,16)
            self.pos=nn.Parameter(torch.randn(2*H,16)*0.02)
            self.seq=nn.TransformerEncoder(nn.TransformerEncoderLayer(16,2,32,0.0,batch_first=True),1,enable_nested_tensor=False)
            width=16
        elif kind=="graph":
            self.embedding=nn.Embedding(vocab_size,12,padding_idx=0)
            width=2*H*(N+1)+48
        else: width=2*H*(N+1)
        self.head=nn.Sequential(nn.Linear(width+5,32),nn.ReLU(),nn.Linear(32,N))
    def forward(self,x,c,ids,g):
        if self.kind=="gru":
            _,z=self.seq(x.reshape(-1,H,N+1))
            z=z[0].reshape(len(x),32)
        elif self.kind=="transformer":
            z=self.seq(self.proj(x.reshape(-1,2*H,N+1))+self.pos).mean(1)
        elif self.kind=="graph":
            ng=self.embedding(g)
            avg=ng.sum(2)/(g.ne(0).sum(2,keepdim=True).clamp(min=1))
            z=torch.cat([x.flatten(1),self.embedding(ids).flatten(1),avg.flatten(1)],1)
        else: z=x.flatten(1)
        return self.head(torch.cat([z,c],1))

def contextual(inning,ph):
    return np.concatenate([np.eye(2,dtype=np.float32)[inning],np.eye(3,dtype=np.float32)[ph]],axis=1)

def features(df,vocab):
    bh,bg,bi,bl=role_history(df,"bat","bowl",vocab)
    oh,og,oi,ol=role_history(df,"bowl","bat",vocab)
    x=np.stack([bh[bi],oh[oi]],axis=1)
    g=np.stack([bg[bi],og[oi]],axis=1)
    ids=np.stack([df.bat.map(vocab).fillna(0).to_numpy(np.int64),df.bowl.map(vocab).fillna(0).to_numpy(np.int64)],axis=1)
    c=contextual(df.inning.to_numpy(),df.phase.to_numpy())
    return (x,c,ids,g),{"bat":bl,"bowl":ol}
def batches(arr,idx,batch=2048):
    for start in range(0,len(idx),batch):
        ix=idx[start:start+batch]
        yield ix,[torch.from_numpy(a[ix]) for a in arr]
def logits(model,arr,idx):
    model.eval()
    with torch.no_grad():
        return np.concatenate([model(*v).numpy() for _,v in batches(arr,idx)])
def loss(p,y):
    return float(-np.log(np.clip(p[np.arange(len(y)),y],1e-12,1)).mean())
def temperature(z,y):
    return float(minimize_scalar(lambda t:loss(softmax(z/t,axis=1),y),bounds=(0.4,3),method="bounded").x)
def flat(arr):
    x,c,_,_=arr
    return np.concatenate([x.reshape(len(x),-1),c],axis=1)
def model_factory(name):
    if name=="xgboost":
        from xgboost import XGBClassifier
        return XGBClassifier(n_estimators=60,max_depth=5,learning_rate=.12,tree_method="hist",n_jobs=2,random_state=SEED)
    if name=="lightgbm":
        from lightgbm import LGBMClassifier
        return LGBMClassifier(n_estimators=60,num_leaves=24,learning_rate=.12,n_jobs=2,random_state=SEED,verbosity=-1)
    if name=="catboost":
        from catboost import CatBoostClassifier
        return CatBoostClassifier(iterations=60,depth=5,learning_rate=.12,thread_count=2,random_seed=SEED,verbose=False,allow_writing_files=False)
    raise ValueError(name)

def train(args):
    torch.set_num_threads(2)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    out=pathlib.Path(args.output)
    out.mkdir(parents=True,exist_ok=True)
    df,excluded=read_archive(args.archive,args.format,args.gender)
    tr=np.flatnonzero(df.day.to_numpy()<=FIT_END)
    ca=np.flatnonzero((df.day.to_numpy()>FIT_END)&(df.day.to_numpy()<=CAL_END))
    te=np.flatnonzero(df.day.to_numpy()>CAL_END)
    if min(len(tr),len(ca),len(te))<1000: raise ValueError("insufficient time-split data")
    y=df.y.to_numpy(np.int64)
    vocab={p:i+1 for i,p in enumerate(sorted(set(df.bat.iloc[tr])|set(df.bowl.iloc[tr])))}
    arr,history=features(df,vocab)
    freq=np.bincount(y[tr],minlength=N)+1
    freq=freq/freq.sum()
    baseline=loss(np.broadcast_to(freq,(len(te),N)),y[te])
    print("SPLITS",len(tr),len(ca),len(te),"BASELINE",baseline,flush=True)
    meta={"format":args.format,"gender":args.gender,"classes":CLASSES,"source_sha256":sha(args.archive),"data_end":str(df.available.max()),"fit_end":FIT_END,"cal_end":CAL_END,"historical_test_rows":len(te),"train_rows":len(tr),"cal_rows":len(ca),"excluded":excluded,"baseline_loss":baseline,"models":{}}
    joblib.dump({"vocab":vocab,"history":history},out/"history.joblib",compress=3)
    pc,pt=[],[]
    names=[]
    for name in MODELS:
        model=Specialist(name,len(vocab)+1)
        opt=torch.optim.AdamW(model.parameters(),lr=.004)
        rng=np.random.default_rng(SEED)
        best=float("inf")
        for epoch in range(args.epochs):
            model.train()
            for ix,v in batches(arr,rng.permutation(tr)):
                opt.zero_grad()
                l=nn.functional.cross_entropy(model(*v),torch.from_numpy(y[ix]))
                l.backward()
                opt.step()
            z=logits(model,arr,ca)
            vloss=loss(softmax(z,axis=1),y[ca])
            if vloss<best:
                best=vloss
                torch.save(model.state_dict(),out/(name+".pt"))
            print("EPOCH",name,epoch,vloss,flush=True)
        model.load_state_dict(torch.load(out/(name+".pt"),weights_only=True))
        z=logits(model,arr,ca)
        t=temperature(z,y[ca])
        pc.append(softmax(z/t,axis=1));pt.append(softmax(logits(model,arr,te)/t,axis=1))
        names.append(name)
        meta["models"][name]={"file":name+".pt","temperature":t,"historical_test_loss":loss(pt[-1],y[te])}
        print("MODEL",name,meta["models"][name],flush=True)
    X=flat(arr)
    for name in ["xgboost","lightgbm","catboost"]:
        m=model_factory(name)
        m.fit(X[tr],y[tr])
        if list(m.classes_)!=list(range(N)): raise ValueError("class order")
        joblib.dump(m,out/(name+".joblib"),compress=3)
        z=np.log(np.clip(m.predict_proba(X[ca]),1e-12,1))
        t=temperature(z,y[ca])
        pc.append(softmax(z/t,axis=1));pt.append(softmax(np.log(np.clip(m.predict_proba(X[te]),1e-12,1))/t,axis=1))
        names.append(name)
        meta["models"][name]={"file":name+".joblib","temperature":t,"historical_test_loss":loss(pt[-1],y[te])}
        print("MODEL",name,meta["models"][name],flush=True)
    # Train the specialist fusion on calibration dates only; no test-set selection.
    a=np.stack([p[np.arange(len(ca)),y[ca]] for p in pc],axis=1).astype(np.float64)
    fit=minimize(lambda w:-np.log(np.clip(a@w,1e-12,1)).mean(),np.full(len(names),1/len(names)),method="SLSQP",bounds=[(0,1)]*len(names),constraints=[{"type":"eq","fun":lambda w:w.sum()-1}],options={"ftol":1e-11,"maxiter":200})
    if not fit.success: raise RuntimeError(fit.message)
    weights=np.maximum(fit.x,0);weights/=weights.sum()
    mix=sum(w*p for w,p in zip(weights,pt))
    meta["fusion"]={"weights":dict(zip(names,map(float,weights))),"historical_test_loss":loss(mix,y[te]),"cal_loss":float(fit.fun)}
    for m in meta["models"].values(): m["sha256"]=sha(out/m["file"])
    meta["history_sha256"]=sha(out/"history.joblib")
    (out/"manifest.json").write_text(json.dumps(meta,indent=2,allow_nan=False))
    print("COMPLETE",json.dumps(meta),flush=True)

def load_bundle(path,date,fmt,gender,manifest_sha256):
    # Only operator-trusted, hash-pinned artifact directories may be supplied.
    path=pathlib.Path(path)
    if sha(path/"manifest.json")!=manifest_sha256: raise ValueError("trusted manifest hash mismatch")
    meta=json.loads((path/"manifest.json").read_text())
    if meta["format"]!=fmt or meta["gender"]!=gender or not date>meta["data_end"]: raise ValueError("fixture scope/date incompatible")
    if sha(path/"history.joblib")!=meta["history_sha256"]: raise ValueError("history hash mismatch")
    state=joblib.load(path/"history.joblib")
    models={}
    for name,m in meta["models"].items():
        p=path/m["file"]
        if sha(p)!=m["sha256"]: raise ValueError("model hash mismatch")
        if name in MODELS:
            model=Specialist(name,len(state["vocab"])+1)
            model.load_state_dict(torch.load(p,weights_only=True,map_location="cpu"))
            models[name]=model.eval()
        else: models[name]=joblib.load(p)
    if meta["fusion"]["historical_test_loss"]>=meta["baseline_loss"]: raise ValueError("fusion fails historical baseline")
    return meta,state,models

def fixture_predictions(bundle,fixture,manifest_sha256,specialist="fusion"):
    fmt,gender=fixture["format"],fixture["gender"]
    if len(fixture["teams"])!=2 or any(len(t)!=11 or len(set(t))!=11 for t in fixture["teams"]) or len(set(fixture["teams"][0]+fixture["teams"][1]))!=22: raise ValueError("confirmed 22 distinct canonical player IDs required")
    meta,state,models=load_bundle(bundle,fixture["date"],fmt,gender,manifest_sha256)
    vocab=state["vocab"]
    rows=[]
    for inning in (0,1):
        for bats in (0,1):
            for batter in fixture["teams"][bats]:
                for bowler in fixture["teams"][1-bats]:
                    for ph in range(3):
                        rows.append((batter,bowler,inning,ph))
    x=np.zeros((len(rows),2,H,N+1),np.float32)
    g=np.zeros((len(rows),2,K),np.int64)
    ids=np.zeros((len(rows),2),np.int64)
    for i,(batter,bowler,_,_) in enumerate(rows):
        for j,(role,player) in enumerate([("bat",batter),("bowl",bowler)]):
            ids[i,j]=vocab.get(player,0)
            if player not in state["history"][role]: continue
            seq,edges=state["history"][role][player]
            x[i,j,-len(seq):]=seq
            prior=[vocab[o] for o,_ in sorted(edges,key=lambda t:(-t[1],t[0])) if o in vocab][:K]
            g[i,j,:len(prior)]=prior
    c=contextual(np.array([r[2] for r in rows]),np.array([r[3] for r in rows]))
    arr=(x,c,ids,g)
    p={}
    for name,model in models.items():
        z=logits(model,arr,np.arange(len(rows))) if name in MODELS else np.log(np.clip(model.predict_proba(flat(arr)),1e-12,1))
        p[name]=softmax(z/meta["models"][name]["temperature"],axis=1)
    if specialist=="fusion":
        weights=meta["fusion"]["weights"]
        blend=sum(weights[k]*v for k,v in p.items())
    else:
        if specialist not in p or meta["models"][specialist]["historical_test_loss"]>=meta["baseline_loss"]:
            raise ValueError("standalone specialist fails historical baseline or is unavailable")
        weights={k:float(k==specialist) for k in p}
        blend=p[specialist]
    if not np.isfinite(blend).all() or not np.allclose(blend.sum(1),1): raise ValueError("invalid probabilities")
    return {"fixture":fixture,"classes":list(CLASSES),"data_end":meta["data_end"],"manifest_sha256":sha(pathlib.Path(bundle)/"manifest.json"),"weights":weights,**({"selected_model":specialist} if specialist!="fusion" else {}),"missing_role_history":sorted({role+":"+player for role,t in [("bat",fixture["teams"][0]+fixture["teams"][1]),("bowl",fixture["teams"][0]+fixture["teams"][1])] for player in t if player not in state["history"][role]}),"predictions":[{"batter":r[0],"bowler":r[1],"innings":r[2]+1,"phase":r[3],"probabilities":v.tolist()} for r,v in zip(rows,blend)]}

def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="command",required=True)
    t=sub.add_parser("train")
    t.add_argument("--archive",required=True)
    t.add_argument("--format",choices=["t20","odi"],required=True)
    t.add_argument("--gender",choices=["male","female"],required=True)
    t.add_argument("--output",required=True)
    t.add_argument("--epochs",type=int,default=3)
    s=sub.add_parser("predict")
    s.add_argument("--bundle",required=True)
    s.add_argument("--fixture",required=True)
    s.add_argument("--manifest-sha256",required=True)
    s.add_argument("--specialist",default="fusion",choices=["fusion",*MODELS,"xgboost","lightgbm","catboost"])
    s.add_argument("--output",required=True)
    sim=sub.add_parser("simulate")
    sim.add_argument("--bundle",required=True)
    sim.add_argument("--manifest-sha256",required=True)
    sim.add_argument("--specialist",default="fusion",choices=["fusion",*MODELS,"xgboost","lightgbm","catboost"])
    sim.add_argument("--fixture",required=True)
    sim.add_argument("--evidence-directory",required=True)
    sim.add_argument("--output",required=True)
    sim.add_argument("--simulations",type=int,default=100)
    a=p.parse_args()
    if a.command=="train": train(a)
    else:
        torch.set_num_threads(2)
        raw=json.loads(pathlib.Path(a.fixture).read_text())
        if a.command=="predict":
            result=fixture_predictions(a.bundle,raw,a.manifest_sha256,a.specialist)
        else:
            from gl_engine.intelligence.pipeline import Fixture,analyze_fixture
            f=Fixture.model_validate(raw)
            if any(p.id is None for p in f.team_a+f.team_b):
                raise ValueError("Simulation requires canonical identities")
            compact={"match_id":f.match_id,"date":f.match_date.isoformat(),"gender":f.gender,
                     "format":"t20" if f.format in ("IT20","T20") else f.format.lower(),
                     "teams":[[p.id for p in side] for side in (f.team_a,f.team_b)]}
            result=analyze_fixture(f,directory=a.evidence_directory,n_sims=a.simulations,
                include_samples=True,audit_ledgers=True,persist=False,
                ensemble_prediction=fixture_predictions(a.bundle,compact,a.manifest_sha256,a.specialist),
                ensemble_manifest_sha256=a.manifest_sha256)
        pathlib.Path(a.output).write_text(json.dumps(result,allow_nan=False))
if __name__=="__main__": main()
