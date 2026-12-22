"""Checksum-bound T20 scenario probabilities, distinct from player simulation.

The artifact was fitted on historical match-state counts. Its event classes are
not interchangeable with the production delivery engine's run/wicket outcomes.
"""
from datetime import date
from functools import lru_cache
import hashlib
import json
import math

BUCKET = "disha11-cricket-data-prod"
PREFIX = "gl_research/runs/t20-scenario-training/20261221-v3/"
REVISION = "11aa22cb42838fd97290a86b05bd1aa1ccae6743"
ARTIFACTS = {
    "male": "4c17d3d9764a2b6226f352774cc1e56ac2ebda4b206b5508954ac1ec9659a252",
    "female": "e61eecb3c66ee792f976181ccd3dfdfcc26e63ca7130cd7d0415cf54d29b6890",
}
OUTCOMES = ("dot", "one", "two", "three", "four", "six", "wide", "no_ball", "dismissal", "other")
LEAGUES = {"bbl", "wbbl", "ipl", "ilt20", "sa20", "psl", "cpl", "bpl", "lpl", "international", "other_domestic"}
FIELDS = {"innings", "legal_balls", "runs", "wickets", "recent_runs", "recent_wickets",
          "target", "free_hit", "toss_won_by_batting_side"}
ZERO = (0,) * len(OUTCOMES)


def _bucket(value, cuts):
    return sum(value >= c for c in cuts)


def _integer(data, name, lo, hi):
    value = data[name]
    if type(value) is not int or not lo <= value <= hi:
        raise ValueError(f"Invalid {name}")
    return value


def state_key(state):
    """Exact training feature boundaries; all coordinates precede next delivery."""
    if not isinstance(state, dict) or set(state) != FIELDS:
        raise ValueError("Exact pre-delivery state fields required")
    innings = _integer(state, "innings", 1, 2) - 1
    balls = _integer(state, "legal_balls", 0, 119)
    runs = _integer(state, "runs", 0, 2000)
    wickets = _integer(state, "wickets", 0, 9)
    recent_runs = _integer(state, "recent_runs", 0, runs)
    recent_wickets = _integer(state, "recent_wickets", 0, wickets)
    target = _integer(state, "target", 0, 2001)
    if (innings == 0 and target != 0) or (innings == 1 and target <= runs):
        raise ValueError("Target must be zero in innings one or above current runs in innings two")
    if balls < 12 and (recent_runs != runs or recent_wickets != wickets):
        raise ValueError("Recent state before 12 legal balls must equal innings totals")
    if any(type(state[k]) is not bool for k in ("free_hit", "toss_won_by_batting_side")):
        raise ValueError("Explicit boolean free-hit and toss states required")
    phase = _bucket(balls, (36, 90))
    wk = _bucket(wickets, (2, 4, 7))
    tempo = _bucket(runs * 6 / balls, (6, 8, 10)) if balls >= 6 else 4
    pressure = _bucket((target-runs)*6/(120-balls), (6, 8, 10, 12)) if innings else 5
    momentum = min(recent_wickets, 2)
    recovery = int(momentum == 0 and wickets >= 2 and recent_runs >= 14 and balls >= 12)
    target_band = _bucket(target, (130, 160, 190, 220)) if innings else 5
    return (innings, phase, wk, tempo, pressure, momentum, recovery, target_band,
            int(state["free_hit"]), int(state["toss_won_by_batting_side"]))


def _counts(v):
    if not isinstance(v, list) or len(v) != len(OUTCOMES) or any(type(x) is not int or x < 0 for x in v):
        raise RuntimeError("Invalid scenario count row")
    return tuple(v)


def _smoothed(counts, parent, strength):
    denom = sum(counts) + strength
    return tuple((x + strength*p)/denom for x, p in zip(counts, parent))


class ContextModel:
    def __init__(self, artifact, gender):
        if (artifact.get("schema") != "t20_pre_delivery_context_v2" or
                tuple(artifact.get("outcomes", ())) != OUTCOMES or
                artifact.get("gender") != gender or artifact.get("revision") != REVISION or
                artifact.get("promotion") is not False):
            raise RuntimeError("Scenario model provenance/schema mismatch")
        self.gender = gender
        self.cutoff = date.fromisoformat(artifact["split_cutoffs"][1])
        self.fit_cutoff = date.fromisoformat(artifact["split_cutoffs"][0])
        if self.fit_cutoff >= self.cutoff:
            raise RuntimeError("Invalid chronological scenario model cutoffs")
        self.global_counts = _counts(artifact["global_counts"])
        self.global_prior = _smoothed(self.global_counts, (0.1,)*10, 10)
        self.tables = {}
        for name, size in (("phase_counts", 2), ("state_counts", 10),
                           ("league_state_counts", 11), ("venue_phase_counts", 4)):
            rows = {}
            for k, v in artifact[name]:
                if not isinstance(k, list) or len(k) != size:
                    raise RuntimeError("Invalid scenario key")
                key = tuple(k)
                if key in rows:
                    raise RuntimeError("Duplicate scenario key")
                rows[key] = _counts(v)
            self.tables[name] = rows
        self.a, self.b = artifact["prior_strengths"]
        self.phase_strength = artifact["phase_prior_strength"]
        self.venue_strength = artifact["venue_prior_strength"]
        self.venue_weight = artifact["venue_weight"]
        if (any(type(x) not in (int,float) or not math.isfinite(x) or x <= 0
                for x in (self.a,self.b,self.phase_strength,self.venue_strength)) or
                type(self.venue_weight) not in (int,float) or not 0 <= self.venue_weight <= 1):
            raise RuntimeError("Invalid scenario smoothing parameters")

    def predict(self, state, *, league, venue, match_date):
        if not isinstance(league, str) or league.lower() not in LEAGUES:
            raise ValueError("Explicit supported league cohort required")
        league = league.lower()
        if not isinstance(venue, str) or not 1 <= len(venue) <= 200:
            raise ValueError("Explicit venue name required")
        if not isinstance(match_date,str) or date.fromisoformat(match_date) < self.cutoff:
            raise ValueError("Match date precedes frozen model selection cutoff")
        key = state_key(state)
        ps = self.tables["phase_counts"].get(key[:2], ZERO)
        ss = self.tables["state_counts"].get(key, ZERO)
        ls = self.tables["league_state_counts"].get((league,)+key, ZERO)
        vs = self.tables["venue_phase_counts"].get((league,venue)+key[:2], ZERO)
        phase = _smoothed(ps, self.global_prior, self.phase_strength)
        pooled = _smoothed(ss, phase, self.a)
        local = _smoothed(ls, pooled, self.b)
        venue_p = _smoothed(vs, phase, self.venue_strength)
        values = [(1-self.venue_weight)*p + self.venue_weight*q for p,q in zip(local,venue_p)]
        return {"probabilities": dict(zip(OUTCOMES, values)),
                "support_counts": {"phase":sum(ps),"state":sum(ss),"league_state":sum(ls),"venue_phase":sum(vs)},
                "venue_exact_match": bool(sum(vs)), "league_state_observed": bool(sum(ls)),
                "phase": ("powerplay","middle","death")[key[1]],
                "probability_scope":"NEXT_DELIVERY_EVENT_NOT_PLAYER_OR_MATCH_WIN_PROBABILITY"}


@lru_cache(maxsize=4)
def load(s3, gender):
    if gender not in ARTIFACTS:
        raise ValueError("Gender must be male or female")
    response = s3.get_object(Bucket=BUCKET, Key=PREFIX+gender+"-context-model.json")
    body = response["Body"]
    try:
        raw = body.read(4*1024*1024+1)
    finally:
        body.close()
    if len(raw) > 4*1024*1024 or hashlib.sha256(raw).hexdigest() != ARTIFACTS[gender]:
        raise RuntimeError("Scenario model checksum mismatch")
    return ContextModel(json.loads(raw), gender)


def evaluate(s3, *, gender, match_date, league, venue, states):
    if not isinstance(states,list) or not 1 <= len(states) <= 32:
        raise ValueError("Provide 1-32 explicit pre-delivery states")
    model = load(s3, gender)
    return {"status":"T20_CONTEXT_MODEL_INFERENCE",
            "artifact_sha256":ARTIFACTS[gender], "training_revision":REVISION,
            "model_selection_cutoff":model.cutoff.isoformat(),
            "mode":"AUXILIARY_RESEARCH_NOT_PLAYER_SIMULATOR",
            "rank_calibrated":False,"player_simulator_modified":False,
            "predictions":[model.predict(s,league=league,venue=venue,match_date=match_date) for s in states]}
