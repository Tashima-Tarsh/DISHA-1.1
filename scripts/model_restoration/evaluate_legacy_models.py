"""Restore legacy boosting/neural artifacts with the original train-only encoders."""
import argparse, hashlib, json, os, pathlib, sys, time
import joblib, numpy as np, pandas as pd, torch
from sklearn.preprocessing import OrdinalEncoder, LabelEncoder
from torch import nn
ROOT = OUT = None
# Only deserialize the exact trusted model artifacts audited on 2026-12-22.
TRUSTED_SHA256 = {
    "T20_lightgbm": "4b305e43545a5cbf2aea85414f6216d151b9fc03814d04cefecbca0d990389cf",
    "T20_xgboost": "9b3a84c620e846233c9d68e6d92c42a3404036a7381c75724342dd32b94eaf89",
    "T20_catboost": "28ac723fde4aeb94b4877245f800ecfe7fa5b67aec5784c2e1ca023dbfab029e",
    "T20_optuna": "4ed79968452888e20e9df36e0a10ba1ed1d833c8727d1b40511c9b6d92f543d6",
    "T20_pytorch": "9681ad7c27f03e7ab17c273ce286e0831b3f2e98b28545e73eb6506fa3572289",
    "ODI_lightgbm": "99d1305308a678e7377fa36f8964a81301a25914cf137195f52bfddfa779aace",
    "ODI_xgboost": "894827bb51e341f3f4b08c81170cd53b66bb8a48c653d1a91138ebd1f579c426",
    "ODI_catboost": "1c1e57bb73e9314e23a84af9f8310b852eb748ae184f98105c3814d4ead93f52",
    "ODI_optuna": "0815f8e10fc23b33c5753a860c606b146e4ce790f5b08b315ef4aff2bdfe4709"
}
META = ['match_id','date','format','competition','innings','over','ball','phase','batting_team','bowling_team','toss_winner','toss_decision','batter','bowler']
EXPECTED={'T20':'42b9f21ae14638224f2cf83f421b56950eff9095ee7acb828981a50507b66ad8','ODI':'f24ab707cd30a69a88d9c8296b66ecfd3096131f8fdaf199f6cd6a89625a2bcd'}
class Net(nn.Module):
    def __init__(self,d,k):
        super().__init__()
        self.net=nn.Sequential(nn.Linear(d,128),nn.ReLU(),nn.Dropout(.2),nn.Linear(128,64),nn.ReLU(),nn.Dropout(.2),nn.Linear(64,k))
    def forward(self,x): return self.net(x)
def digest(path):
    with open(path,'rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def score(p,y,base,match_ids):
    if p.shape!=(len(y),len(base)) or not np.isfinite(p).all() or np.min(p)<0 or not np.allclose(p.sum(1),1,atol=1e-5): raise ValueError('invalid probability matrix')
    row=np.arange(len(y))
    loss=-np.log(np.clip(p[row,y],1e-15,1))
    base_loss=-np.log(np.clip(base[y],1e-15,1))
    o=np.eye(len(base))[y]
    _,groups=np.unique(match_ids,return_inverse=True)
    delta=np.bincount(groups,weights=loss-base_loss); n=np.bincount(groups)
    rng=np.random.default_rng(42)
    draws=rng.integers(0,len(n),size=(2000,len(n)))
    boot=delta[draws].sum(1)/n[draws].sum(1)
    return dict(log_loss=float(loss.mean()),brier_multiclass=float(np.square(p-o).sum(1).mean()),frequency_baseline_log_loss=float(base_loss.mean()),test_matches=int(len(n)),test_deliveries=len(y),mean_delta=float((loss-base_loss).mean()),paired_match_bootstrap_ci95=np.quantile(boot,[.025,.975]).tolist(),production_promotion=False)
def scale(p,T):
    q=np.log(np.clip(p,1e-12,1))/T
    q=np.exp(q-q.max(1,keepdims=True))
    return q/q.sum(1,keepdims=True)
def write_report(report):
    p=OUT/'results.json.tmp'
    p.write_text(json.dumps(report,indent=2,allow_nan=False))
    p.replace(OUT/'results.json')
def main():
    global ROOT, OUT
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=pathlib.Path, required=True)
    parser.add_argument('--out', type=pathlib.Path, required=True)
    parser.add_argument('--retrain-dir', type=pathlib.Path)
    args = parser.parse_args()
    ROOT, OUT = args.root, args.out
    OUT.mkdir(parents=True, exist_ok=False)
    report={'protocol':{'original_training_encoder':'OrdinalEncoder(handle_unknown=use_encoded_value, unknown_value=-1)','encoder_fit':'training dates only; 2023-12-31 cutoff','calibration':'stored checkpoint temperature; ODI Optuna has no dedicated checkpoint and is explicitly diagnostic','evaluation':'reproduction on previously examined historical holdout, NOT fresh independent evidence','production_promotion':False},'models':{},'errors':{},'recent_retraining':{}}
    write_report(report)
    torch.set_num_threads(2)
    for fmt,families in [('T20',['lightgbm','xgboost','catboost','optuna','pytorch']),('ODI',['lightgbm','xgboost','catboost','optuna'])]:
        f=ROOT/f'{fmt.lower()}_delivery_features.parquet'
        if digest(f)!=EXPECTED[fmt]: raise ValueError('dataset hash mismatch '+fmt)
        df=pd.read_parquet(f)
        features=[c for c in df.columns if c not in META+['target']]
        train=df[df.date<='2023-12-31']
        test=df[df.date>'2024-12-31']
        enc=OrdinalEncoder(handle_unknown='use_encoded_value',unknown_value=-1).fit(train[features])
        label=LabelEncoder().fit(train.target)
        X=enc.transform(test[features])
        y=label.transform(test.target)
        base=np.bincount(label.transform(train.target),minlength=len(label.classes_));base=base/base.sum()
        joblib.dump({'encoder':enc,'labels':label,'features':features,'dataset_sha256':EXPECTED[fmt]},OUT/f'{fmt.lower()}_original_encoder.joblib',compress=3)
        for family in families:
            key=f'{fmt}_{family}'
            try:
                stem=f'{fmt.lower()}_{family}'
                if fmt=='ODI' and family=='optuna': stem='odi_lightgbm_optuna'
                path=ROOT/'models'/(stem+('.pt' if family=='pytorch' else '.joblib'))
                ck=ROOT/'models'/(stem+'_checkpoint.json')
                if digest(path) != TRUSTED_SHA256[key]: raise ValueError('untrusted model digest')
                dedicated=ck.exists()
                if not dedicated: ck=ROOT/'models'/'odi_lightgbm_checkpoint.json'
                cp=json.loads(ck.read_text())
                if cp['dataset_sha256']!=EXPECTED[fmt] or list(cp['feature_schema'])!=features: raise ValueError('checkpoint schema mismatch')
                if family=='pytorch':
                    model=Net(X.shape[1],len(label.classes_))
                    model.load_state_dict(torch.load(path,map_location='cpu',weights_only=True));model.eval()
                    with torch.no_grad(): raw=torch.softmax(model(torch.as_tensor(X,dtype=torch.float32)),dim=1).numpy()
                else:
                    model=joblib.load(path)
                    if hasattr(model,'set_params'):
                        try: model.set_params(n_jobs=2)
                        except Exception: pass
                    if hasattr(model,'classes_') and list(model.classes_)!=list(range(len(label.classes_))): raise ValueError('class order mismatch')
                    raw=model.predict_proba(X)
                T=float(cp['metrics']['temperature']) if dedicated else 1.0
                metrics=score(scale(np.asarray(raw,dtype=float),T),y,base,test.match_id.to_numpy())
                metrics.update(artifact_sha256=digest(path),dataset_sha256=EXPECTED[fmt],encoder_sha256=digest(OUT/f'{fmt.lower()}_original_encoder.joblib'),restore_verified=True,temperature=T,temperature_checkpoint_dedicated=dedicated,checkpoint_log_loss=cp['metrics']['log_loss'] if dedicated else None)
                report['models'][key]=metrics
                print(key,metrics['log_loss'],metrics['frequency_baseline_log_loss'],flush=True)
            except Exception as e:
                report['errors'][key]=str(e)
                print(key,'ERROR',str(e),flush=True)
            write_report(report)
        del df,train,test,X,enc
    for name in ['bbl-male','all-t20-male','all-t20-female','all-odi-male','all-odi-female']:
        if args.retrain_dir is None: continue
        p=args.retrain_dir/'status'/f'{name}.json'
        if p.exists(): report['recent_retraining'][name]=json.loads(p.read_text())
    write_report(report)
    print('DONE',OUT,flush=True)
if __name__=='__main__': main()
