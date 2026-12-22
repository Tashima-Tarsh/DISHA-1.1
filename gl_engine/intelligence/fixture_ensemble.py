"""Strict fixture-specific interoperable predictions from trained delivery specialists."""
from datetime import date
import re
import numpy as np
from .delivery import OUTCOMES, PHASES, WICKET

class FixtureEnsembleDelivery:
    """No executable model deserialization in the simulator or Lambda."""
    contextual=False

    def __init__(self, prediction, *, fixture, team_a, team_b, manifest_sha256):
        self.match_format="T20" if fixture.format=="IT20" else fixture.format
        if self.match_format not in ("T20","ODI"):
            raise ValueError("Ensemble not trained for this format")
        supplied=prediction["fixture"]
        if (supplied.get("match_id")!=fixture.match_id or supplied.get("date")!=fixture.match_date.isoformat()
            or supplied.get("gender")!=fixture.gender or supplied.get("format")!=self.match_format.lower()):
            raise ValueError("Ensemble prediction fixture scope mismatch")
        a,b=set(team_a),set(team_b)
        if len(a)!=11 or len(b)!=11 or a&b or [set(x) for x in supplied["teams"]]!=[a,b]:
            raise ValueError("Ensemble prediction playing XI mismatch")
        if (not isinstance(manifest_sha256,str) or not re.fullmatch(r"[0-9a-f]{64}",manifest_sha256)
            or prediction.get("manifest_sha256")!=manifest_sha256):
            raise ValueError("Ensemble manifest digest mismatch")
        if date.fromisoformat(prediction["data_end"])>=fixture.match_date:
            raise ValueError("Ensemble data must predate fixture")
        if prediction["classes"]!=OUTCOMES:
            raise ValueError("Ensemble outcome order mismatch")
        w=prediction["weights"]
        if set(w)!={"mlp","gru","transformer","graph","xgboost","lightgbm","catboost"} or any(
            isinstance(v,bool) or not isinstance(v,(int,float)) or not np.isfinite(v) or not 0<=v<=1 for v in w.values()
        ) or not np.isclose(sum(w.values()),1):
            raise ValueError("Invalid learned specialist weights")
        self.artifact={"version":"fixture-specialist-ensemble-v1","status":"HISTORICALLY_EVALUATED_DELIVERY_ENSEMBLE",
                       "gender":fixture.gender,"as_of":prediction["data_end"],"contextual":False,
                       "scope":"Nine-event specialist fusion; not full fantasy-score calibration"}
        self.weights=dict(w)
        self.selected_model=prediction.get("selected_model","fusion")
        if self.selected_model!="fusion" and (self.selected_model not in w or w[self.selected_model]!=1):
            raise ValueError("Standalone specialist probability binding mismatch")
        self.manifest_sha256=manifest_sha256
        self.weather_effect=prediction.get("weather_effect",{"applied":False,"status":"not_requested"})
        self.missing=set(prediction["missing_role_history"])
        self.table={}
        if len(prediction["predictions"])!=2*2*11*11*3:
            raise ValueError("Incomplete fixture prediction table")
        for row in prediction["predictions"]:
            bat,bowl,inn,phase=row["batter"],row["bowler"],row["innings"],row["phase"]
            if not ((bat in a and bowl in b) or (bat in b and bowl in a)) or type(inn) is not int or inn not in (1,2) or type(phase) is not int or not 0<=phase<3:
                raise ValueError("Ensemble prediction row outside fixture")
            key=(bat,bowl,inn,PHASES[phase])
            if key in self.table: raise ValueError("Duplicate fixture prediction")
            p=np.asarray(row["probabilities"],dtype=float)
            if p.shape!=(len(OUTCOMES),) or not np.isfinite(p).all() or (p<0).any() or not np.isclose(p.sum(),1,rtol=1e-6,atol=1e-8):
                raise ValueError("Invalid delivery distribution")
            regular=p/p.sum()
            hit=regular.copy();hit[WICKET]=0
            if hit.sum()<=0: raise ValueError("Invalid free-hit distribution")
            hit/=hit.sum()
            regular.setflags(write=False);hit.setflags(write=False)
            self.table[key]=(regular,hit)

    def require_coverage(self,batters,bowlers):
        missing=({f"bat:{p}" for p in batters}|{f"bowl:{p}" for p in bowlers})&self.missing
        if missing: raise ValueError("Unobserved specialist role history: "+", ".join(sorted(missing)))

    def prime_innings(self,batters,bowlers,*,venue,innings):
        self.require_coverage(batters,bowlers)
        for batter in batters:
            for bowler in bowlers:
                for phase in PHASES:
                    if (batter,bowler,innings,phase) not in self.table:
                        raise ValueError("Missing fixture specialist matchup")

    def __call__(self,*,batter_id,bowler_id,phase,free_hit=False,**context):
        key=(batter_id,bowler_id,context.get("innings"),phase)
        if key not in self.table: raise ValueError("Missing fixture specialist matchup")
        return self.table[key][bool(free_hit)]

    def metadata(self):
        return {"manifest_sha256":self.manifest_sha256,"applied_weights":self.weights,"selected_model":self.selected_model,
                "missing_role_history":sorted(self.missing),"fixture_specific":True,"weather_effect":self.weather_effect,
                "delivery_model_applied":True}
