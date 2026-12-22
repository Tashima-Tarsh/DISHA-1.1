"""Apply a calibration-learned weather ratio only for verified historical venue scope."""
import datetime as dt
import json
import pathlib
import tempfile
import joblib
import numpy as np
import requests
from train_match_weather import forecast,COUNTRIES,VARIABLES,sha

COMP={"IPL":"Indian Premier League","BBL":"Big Bash League","Indian Premier League":"Indian Premier League","Big Bash League":"Big Bash League"}

def adjust(prediction,request,root):
    """Return the original distribution if the forecast or gate is not eligible."""
    meta={"applied":False,"status":"weather_not_eligible"}
    prediction["weather_effect"]=meta
    f=prediction["fixture"]
    if f["format"]!="t20" or f["gender"]!="male" or request.get("competition") not in COMP:return prediction
    comp=COMP[request["competition"]]
    b=pathlib.Path(root)/"weather-gate"
    try:
        receipt=json.loads((b/"published.json").read_text())
        if sha(b/"manifest.json")!=receipt["manifest_sha256"] or sha(b/"venue_city_map.json")!=receipt["venue_city_map_sha256"]:
            raise ValueError("weather manifest or venue map digest")
        m=json.loads((b/"manifest.json").read_text())
        if not m["weather_increment_validated_on_historical_test"] or f["date"]<=m["data_end"]:
            meta["status"]="weather_gate_or_cutoff_failed";return prediction
        if sha(b/"weather.joblib")!=m["artifact_sha256"]:raise ValueError("weather artifact digest")
        venue=request.get("venue","").strip().casefold()
        cities=json.loads((b/"venue_city_map.json").read_text()).get(comp,{}).get(venue,[])
        if len(cities)!=1:
            meta["status"]="exact_verified_venue_city_unavailable";return prediction
        city=cities[0]
        run=dt.datetime.combine(dt.date.fromisoformat(f["date"])-dt.timedelta(days=1),dt.time(),dt.timezone.utc)
        if run+dt.timedelta(hours=6)>dt.datetime.now(dt.timezone.utc):
            meta["status"]="forecast_run_not_yet_available";return prediction
        cache=pathlib.Path(tempfile.gettempdir())/"disha-weather-effect-cache";cache.mkdir(exist_ok=True)
        weather,evidence=forecast(requests.Session(),city,COUNTRIES[comp],f["date"],cache)
        model=joblib.load(b/"weather.joblib")
        alpha=float(model["weather_weight"])
        if not 0<alpha<=1 or not np.isclose(alpha,m["metrics"]["calibrated_weather_weight"]):raise ValueError("weather weight mismatch")
        offsets={}
        for inn in (1,2):
            for phase in range(3):
                x=model["encoder"].transform([{"competition":comp,"city":city,"innings":str(inn-1),"phase":str(phase)}])
                w=np.column_stack([x,model["normalizer"].transform([weather])])
                base=model["baseline"].predict_proba(x)[0]
                wet=model["model"].predict_proba(w)[0]
                offsets[(inn,phase)]=((1-alpha)*base+alpha*wet)/np.clip(base,1e-12,1)
        adjusted=[]
        for row in prediction["predictions"]:
            p=np.asarray(row["probabilities"])*offsets[(row["innings"],row["phase"])]
            if not np.isfinite(p).all() or p.sum()<=0:raise ValueError("invalid adjusted distribution")
            adjusted.append({**row,"probabilities":(p/p.sum()).tolist()})
        prediction["predictions"]=adjusted
        prediction["weather_effect"]={"applied":True,"status":"calibrated_forecast_ratio_applied","weight":alpha,
            "manifest_sha256":receipt["manifest_sha256"],"venue_city":city,"forecast_evidence":evidence,
            "historical_weather_gate_loss":m["metrics"]["gated_test"],"historical_context_baseline_loss":m["metrics"]["baseline_test"],
            "combined_specialist_weather_validation":False,"pitch_dew_verified":False}
    except (OSError,ValueError,KeyError,TypeError,requests.RequestException):
        meta["status"]="weather_bundle_or_forecast_unavailable"
    return prediction
