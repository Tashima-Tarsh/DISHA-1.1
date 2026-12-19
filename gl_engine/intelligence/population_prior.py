"""Explicit opt-in empirical fallback for resolved but untrained players."""
import json
from importlib.resources import files
import numpy as np
from .delivery import OUTCOMES, PHASES, WICKET

def population_prior():
    data=json.loads(files(__package__).joinpath("observed_phase_prior.json").read_text(encoding="utf-8"))
    if data.get("version")!="observed-phase-prior-v1" or set(data["counts"])!={"male","female"}:
        raise ValueError("Invalid empirical prior")
    for gender in data["counts"]:
        if set(data["counts"][gender])!=set(PHASES):
            raise ValueError("Incomplete phase coverage")
        for phase in PHASES:
            counts=data["counts"][gender][phase]
            if set(counts)!=set(OUTCOMES) or any(type(n) is not int or n<=0 for n in counts.values()):
                raise ValueError("Invalid observed outcome counts")
    return data

class PopulationColdStart:
    """Use actual population phase frequencies if either identity is untrained.

    Never bypass historical identity resolution. Default runtime stays strict.
    """
    def __init__(self, model, *, gender, resolved_ids, prior=None):
        self.model=model
        self.match_format=getattr(model,"match_format","T20")
        self.artifact=model.artifact
        self.index=model.index
        self.resolved_ids=set(resolved_ids)
        self.prior=population_prior() if prior is None else prior
        self.gender=gender
        if gender not in ("male","female") or model.artifact["gender"]!=gender:
            raise ValueError("Model/prior gender mismatch")
        self.unknown_batters=set()
        self.unknown_bowlers=set()
        self.cache={}

    def require_coverage(self,batters,bowlers):
        if not set(batters+bowlers)<=self.resolved_ids:
            raise ValueError("Historical identity resolution required for population fallback")
        self.unknown_batters={p for p in batters if "batter="+p not in self.model.index}
        self.unknown_bowlers={p for p in bowlers if "bowler="+p not in self.model.index}

    def __call__(self,*,batter_id,bowler_id,phase,free_hit=False,**context):
        if batter_id not in self.resolved_ids or bowler_id not in self.resolved_ids:
            raise ValueError("Unresolved identity")
        if phase not in PHASES:raise ValueError("Unknown phase")
        if ("batter="+batter_id in self.model.index and "bowler="+bowler_id in self.model.index):
            return self.model(batter_id=batter_id,bowler_id=bowler_id,phase=phase,free_hit=free_hit,**context)
        context_fn=getattr(self.model,'_context',None)
        venue,innings=(context_fn(context.get('venue'),context.get('innings')) if context_fn else (context.get('venue'),context.get('innings')))
        key=(phase,bool(free_hit),venue,innings)
        if key not in self.cache:
            counts=self.prior["counts"][self.gender][phase]
            p=np.asarray([counts[outcome] for outcome in OUTCOMES],float)
            if free_hit:p[WICKET]=0
            p/=p.sum()
            p.setflags(write=False)
            self.cache[key]=p
        return self.cache[key]

    def metadata(self):
        return {"status":"EMPIRICAL_POPULATION_FALLBACK_RESEARCH_ONLY",
                "source_sha256":self.prior["source_sha256"],"prior_as_of":self.prior["as_of"],
                "query_execution_id":self.prior["query_execution_id"],
                "evaluation_query_id":self.prior["evaluation_query_id"],
                "untrained_batters":sorted(self.unknown_batters),"untrained_bowlers":sorted(self.unknown_bowlers),
                "scope":self.prior["scope"],"individual_skill_estimated":False,
                "free_hit_calibrated":False,"fantasy_distribution_calibrated":False}
