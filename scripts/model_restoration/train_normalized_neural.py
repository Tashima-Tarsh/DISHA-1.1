"""Train a new normalized neural research candidate; do not promote."""
import pathlib,argparse,json,hashlib,copy
import numpy as np,pandas as pd,torch,joblib
from sklearn.preprocessing import OrdinalEncoder,LabelEncoder,StandardScaler
from scipy.optimize import minimize_scalar
from torch import nn
from torch.utils.data import TensorDataset,DataLoader
from evaluate_legacy_models import Net,score,scale,META,EXPECTED,digest
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--root',type=pathlib.Path,required=True)
    ap.add_argument('--out',type=pathlib.Path,required=True)
    args=ap.parse_args();out=args.out;out.mkdir(parents=True,exist_ok=False)
    f=args.root/'t20_delivery_features.parquet'
    if digest(f)!=EXPECTED['T20']: raise ValueError('dataset mismatch')
    torch.manual_seed(42);np.random.seed(42);torch.set_num_threads(2)
    df=pd.read_parquet(f);features=[c for c in df.columns if c not in META+['target']]
    train=df[df.date<='2023-12-31'];val=df[(df.date>'2023-12-31')&(df.date<='2024-12-31')];test=df[df.date>'2024-12-31']
    enc=OrdinalEncoder(handle_unknown='use_encoded_value',unknown_value=-1).fit(train[features])
    labels=LabelEncoder().fit(train.target);std=StandardScaler().fit(enc.transform(train[features]))
    def xy(d):
        return torch.as_tensor(np.clip(std.transform(enc.transform(d[features])),-10,10),dtype=torch.float32),torch.as_tensor(labels.transform(d.target),dtype=torch.long)
    X,y=xy(train);V,z=xy(val);Q,w=xy(test);model=Net(X.shape[1],len(labels.classes_));opt=torch.optim.AdamW(model.parameters(),lr=.001,weight_decay=.01)
    loader=DataLoader(TensorDataset(X,y),batch_size=2048,shuffle=True,generator=torch.Generator().manual_seed(42))
    loss=nn.CrossEntropyLoss();best=float('inf');best_state=None;history=[];patience=0
    def probabilities(a):
        model.eval()
        with torch.no_grad(): return torch.cat([model(batch).softmax(1) for batch in a.split(8192)]).numpy()
    for epoch in range(12):
        model.train()
        for a,b in loader:
            opt.zero_grad();v=loss(model(a),b);v.backward();opt.step()
        p=probabilities(V);val_loss=float(-np.log(np.clip(p[np.arange(len(z)),z.numpy()],1e-15,1)).mean());history.append(val_loss); print(epoch+1,val_loss,flush=True)
        if val_loss<best-1e-5: best=val_loss;best_state=copy.deepcopy(model.state_dict());patience=0
        else: patience+=1
        if patience>=3: break
    model.load_state_dict(best_state);cp=probabilities(V);zy=z.numpy()
    fit=minimize_scalar(lambda t:float(-np.log(np.clip(scale(cp,np.exp(t))[np.arange(len(zy)),zy],1e-15,1)).mean()),bounds=(-2,3),method='bounded')
    T=float(np.exp(fit.x));base=np.bincount(y.numpy(),minlength=len(labels.classes_));base=base/base.sum()
    result=score(scale(probabilities(Q),T),w.numpy(),base,test.match_id.to_numpy());result.update({'scope':'Previously examined legacy holdout; candidate only, not fresh test or promotion','dataset_sha256':digest(f),'temperature':T,'calibration_history':history,'selection':'minimum calibration log loss','production_promotion':False})
    torch.save(model.state_dict(),out/'model.pt');joblib.dump({'encoder':enc,'scaler':std,'labels':labels,'features':features,'temperature':T,'clip':[-10,10]},out/'preprocessing.joblib',compress=3)
    result.update(model_sha256=digest(out/'model.pt'),preprocessing_sha256=digest(out/'preprocessing.joblib'))
    (out/'results.json').write_text(json.dumps(result,indent=2,allow_nan=False));print('DONE',json.dumps(result),flush=True)
if __name__=='__main__': main()
