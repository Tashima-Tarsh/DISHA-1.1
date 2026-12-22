"""Learn incremental city-grid forecast effects on actual IPL/BBL scorecards.

Forecasts use the previous day's 00Z ECMWF initialization, with a six-hour
availability delay and the entire local fixture-date window. No observed or
stitched weather substitutes; publication, city matching and date cutoffs
are audited. The comparison is conditional event log loss, not causal effect.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import pathlib
import time
import zipfile
from zoneinfo import ZoneInfo
import joblib
import numpy as np
import requests
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from scipy.optimize import minimize_scalar
from train_multimodel import event,phase,CLASSES,sha

VARIABLES=["temperature_2m","relative_humidity_2m","dew_point_2m","precipitation","wind_speed_10m","cloud_cover"]
COUNTRIES={"Indian Premier League":"IN","Big Bash League":"AU"}
START="2024-03-16"
END="2026-12-10"
FIT_END="2024-12-31"
CAL_END="2025-12-31"

def get(session,url,params,cache):
    if cache.exists(): return json.loads(cache.read_text())
    response=session.get(url,params=params,timeout=25)
    response.raise_for_status()
    d=response.json()
    if d.get("error"): raise ValueError("provider error")
    cache.write_text(json.dumps(d,allow_nan=False))
    time.sleep(.35)
    return d

def geocode(session,city,country,root):
    key=hashlib.sha256((country+":"+city).encode()).hexdigest()
    d=get(session,"https://geocoding-api.open-meteo.com/v1/search",{"name":city,"countryCode":country,"count":10,"language":"en","format":"json"},root/("geo-"+key+".json"))
    rows=[r for r in d.get("results",[]) if r.get("country_code")==country and r.get("name","").casefold()==city.casefold() and r.get("feature_code","").startswith("PPL")]
    if not rows: raise ValueError("city not exact")
    rows.sort(key=lambda r:r.get("population",0),reverse=True)
    if len(rows)>1 and rows[0].get("population",0)<5*max(1,rows[1].get("population",0)):
        raise ValueError("ambiguous city")
    return rows[0]

def forecast(session,city,country,day,root):
    geo=geocode(session,city,country,root)
    date=dt.date.fromisoformat(day)
    utc=dt.timezone.utc
    start=dt.datetime.combine(date,dt.time(),ZoneInfo(geo["timezone"])).astimezone(utc)
    stop=dt.datetime.combine(date+dt.timedelta(days=1),dt.time(),ZoneInfo(geo["timezone"])).astimezone(utc)
    run=dt.datetime.combine(date-dt.timedelta(days=1),dt.time(),utc)
    if run+dt.timedelta(hours=6)>=start: raise ValueError("forecast cutoff overlap")
    params={"latitude":geo["latitude"],"longitude":geo["longitude"],"run":run.strftime("%Y-%m-%dT%H:%M"),"hourly":",".join(VARIABLES),"models":"ecmwf_ifs","timezone":"UTC"}
    key=hashlib.sha256(json.dumps(params,sort_keys=True).encode()).hexdigest()
    d=get(session,"https://single-runs-api.open-meteo.com/v1/forecast",params,root/("forecast-"+key+".json"))
    hourly=d["hourly"]
    ix=[i for i,t in enumerate(hourly["time"]) if start<=dt.datetime.fromisoformat(t).replace(tzinfo=utc)<stop]
    if not 23<=len(ix)<=25: raise ValueError("incomplete local day")
    matrix=np.array([[hourly[v][i] for v in VARIABLES] for i in ix],float)
    if not np.isfinite(matrix).all(): raise ValueError("missing forecast value")
    return matrix.mean(axis=0).tolist(),{"city_id":geo["id"],"latitude":geo["latitude"],"longitude":geo["longitude"],"timezone":geo["timezone"],"run_utc":run.isoformat(),"forecast_sha256":sha(root/("forecast-"+key+".json")),"city_grid_not_venue":True}

def source(archive):
    with zipfile.ZipFile(archive) as z:
        for name in z.namelist():
            if not name.endswith(".json"):continue
            doc=json.loads(z.read(name)); info=doc["info"]
            comp=info.get("event",{}).get("name")
            if comp not in COUNTRIES or info.get("gender")!="male" or info.get("overs")!=20 or info.get("balls_per_over")!=6 or info.get("outcome",{}).get("method"):continue
            day=info["dates"][0]; created=doc.get("meta",{}).get("created")
            if len(info["dates"])!=1 or not created or not START<=day<=END or created>END or day<=FIT_END<created or day<=CAL_END<created:continue
            if not info.get("city"):continue
            counts=collections.defaultdict(lambda:np.zeros(len(CLASSES),int))
            for inn,inning in enumerate(doc["innings"][:2]):
                if inning.get("super_over"):continue
                free=False
                for over in inning["overs"]:
                    p=phase(over["over"],"t20")
                    for d in over["deliveries"]:
                        result=event(d)
                        if not free and result in CLASSES:counts[(inn,p)][CLASSES.index(result)]+=1
                        extras=d.get("extras",{})
                        free="noballs" in extras or (free and "wides" in extras)
            if counts:yield day,pathlib.Path(name).stem,comp,info["city"],counts

def train(args):
    root=pathlib.Path(args.output);root.mkdir(parents=True,exist_ok=True)
    cache=root/"cache";cache.mkdir(exist_ok=True)
    rows=[];failures=collections.Counter();accepted=[]
    session=requests.Session()
    fixtures=sorted(source(args.archive),key=lambda r:(r[0],r[1]))
    print("WEATHER_FIXTURES",len(fixtures),flush=True)
    for day,mid,comp,city,counts in fixtures:
        try: values,evidence=forecast(session,city,COUNTRIES[comp],day,cache)
        except requests.HTTPError as e:
            failures[str(e.response.status_code)]+=1
            if e.response.status_code==429: break
            continue
        except (requests.RequestException,ValueError,KeyError) as e:
            failures[type(e).__name__+":"+str(e)[:80]]+=1
            continue
        accepted.append({"match_id":mid,"date":day,"competition":comp,"city":city,"forecast":values,**evidence})
        for (inn,p),cnt in counts.items():
            rows.append((day,{"competition":comp,"city":city,"innings":str(inn),"phase":str(p)},values,cnt))
        if len(accepted)%20==0:print("FORECASTS",len(accepted),flush=True)
    (root/"match_forecasts.json").write_text(json.dumps(accepted,allow_nan=False))
    days=np.array([r[0] for r in rows])
    train_idx=np.flatnonzero(days<=FIT_END)
    cal_idx=np.flatnonzero((days>FIT_END)&(days<=CAL_END))
    test_idx=np.flatnonzero(days>CAL_END)
    match_counts=[sum(1 for m in accepted if pred(m["date"])) for pred in [lambda d:d<=FIT_END,lambda d:FIT_END<d<=CAL_END,lambda d:d>CAL_END]]
    if min(match_counts)<20:
        raise ValueError("Insufficient real forecast-linked match counts per split: "+str(match_counts)+"; failures "+str(dict(failures)))
    base=[r[1] for r in rows]
    weather=np.array([r[2] for r in rows])
    counts=np.array([r[3] for r in rows])
    encoder=DictVectorizer(sparse=False)
    B=encoder.fit([base[i] for i in train_idx]).transform(base)
    normalizer=StandardScaler().fit(weather[train_idx])
    W=np.column_stack([B,normalizer.transform(weather)])
    def fit(X):
        i,k=np.nonzero(counts[train_idx])
        return LogisticRegression(C=0.1,max_iter=1000).fit(X[train_idx[i]],k,sample_weight=counts[train_idx[i],k])
    def score(m,X,idx):
        pred=m.predict_proba(X[idx])
        return float(-np.sum(counts[idx]*np.log(np.clip(pred,1e-12,1)))/counts[idx].sum())
    baseline=fit(B);model=fit(W)
    if list(baseline.classes_)!=list(range(len(CLASSES))) or list(model.classes_)!=list(range(len(CLASSES))): raise ValueError("missing outcome classes")
    metrics={"baseline_cal":score(baseline,B,cal_idx),"weather_cal":score(model,W,cal_idx),"baseline_test":score(baseline,B,test_idx),"weather_test":score(model,W,test_idx)}
    # Calibrate a weather contribution, including the legitimate no-effect option.
    def mixed_loss(alpha,idx):
        p=(1-alpha)*baseline.predict_proba(B[idx])+alpha*model.predict_proba(W[idx])
        return float(-np.sum(counts[idx]*np.log(np.clip(p,1e-12,1)))/counts[idx].sum())
    opt=minimize_scalar(lambda a:mixed_loss(a,cal_idx),bounds=(0,1),method="bounded")
    alpha=min([(mixed_loss(0,cal_idx),0.0),(mixed_loss(1,cal_idx),1.0),(float(opt.fun),float(opt.x))])[1]
    metrics.update({"calibrated_weather_weight":alpha,"gated_cal":mixed_loss(alpha,cal_idx),"gated_test":mixed_loss(alpha,test_idx)})
    joblib.dump({"encoder":encoder,"normalizer":normalizer,"baseline":baseline,"model":model,"variables":VARIABLES,"weather_weight":alpha},root/"weather.joblib",compress=3)
    result={"source_archive_sha256":sha(args.archive),"artifact_sha256":sha(root/"weather.joblib"),"forecast_evidence_sha256":sha(root/"match_forecasts.json"),"fit_end":FIT_END,"cal_end":CAL_END,"data_end":END,"last_forecast_match_date":max(m["date"] for m in accepted),"splits_matches":match_counts,"metrics":metrics,"failure_counts":dict(failures),"scope":"Male T20 IPL and BBL, exact city grid; local date averages, not measured pitch dew","weather_increment_validated_on_historical_test":metrics["gated_test"]<metrics["baseline_test"] and alpha>0,"historical_test_reused_for_comparison":True}
    (root/"manifest.json").write_text(json.dumps(result,indent=2,allow_nan=False))
    print("WEATHER_COMPLETE",json.dumps(result),flush=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--archive",required=True)
    parser.add_argument("--output",required=True)
    train(parser.parse_args())
