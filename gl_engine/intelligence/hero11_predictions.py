"""Modelled estimates kept separate from caller observations."""
import json
from functools import lru_cache
from pathlib import Path
import numpy as np


@lru_cache(maxsize=2)
def artifact(name):
    return json.loads(Path(__file__).with_name(name + ".json").read_text())


def _allocate(weights, caps, mass):
    if mass < -.1 or mass > sum(caps)+.1 or mass > sum(caps[weights>0])+.1:
        raise ValueError("Incomplete Hero11 snapshot has incompatible percentage totals")
    if mass <= 0:
        return np.zeros_like(weights)
    lo, hi = 0., 1e6
    for _ in range(50):
        mid = (lo+hi)/2
        if np.minimum(caps, mid*weights).sum() < mass:
            lo = mid
        else:
            hi = mid
    return np.minimum(caps, hi*weights)


def estimate(rows, *, day=None, history=None):
    if history is None:
        history = artifact("hero11_history")
        if day is not None and day > "2026-12-29":
            candidate = artifact("hero11_history_v2")
            if candidate.get("eligible") is True and day > candidate["through"]:
                history = candidate
    players = [p for p in rows if p["eligible"]]
    keys = ["ownership","captain_ownership","vice_ownership"]
    priors = np.array([history["players"].get(p.get("name","").strip().casefold(),
                       [0,50.,100/22,100/22]) for p in players])
    values = np.array([[p[k] for k in keys] for p in players],float)
    missing = np.isnan(values)
    for j, total in enumerate([1100.,100.,100.]):
        mask = missing[:,j]
        if not mask.any():
            continue
        weights = priors[mask,j+1]
        if j == 0:
            minimum = np.nansum(values[mask,1:],axis=1)
            caps = 100 - minimum
        else:
            minimum = np.zeros(mask.sum())
            caps = values[mask,0] - np.nan_to_num(values[mask,3-j])
            weights = weights * (values[mask,0]/priors[mask,1])**1.5
        if np.any(caps < -.1):
            raise ValueError("Captain and vice shares exceed selection share")
        mass = total - np.nansum(values[:,j]) - minimum.sum()
        values[mask,j] = minimum + _allocate(weights, np.maximum(0,caps), mass)
    return {p["id"]: dict(zip(keys,values[i].tolist()),name=p.get("name",p["id"]),
                  historical_matches=int(priors[i,0]),estimated=[k for j,k in enumerate(keys) if missing[i,j]])
            for i,p in enumerate(players)}


def calibrate(rosters, weights, rows, seed):
    """Rake legal roster odds to target selection shares, independent of scoring draws."""
    target = np.array([float(p["ownership"]) / 100 if p["eligible"] else 0. for p in rows])
    observed = float(target.sum()*100)
    if abs(target.sum()-11) > .05:
        if abs(target.sum()-11) > 1:
            return weights, {"status":"INCONSISTENT_SELECTION_TOTAL","total_pct":observed}
        # A snapshot can omit reserve players. Condition on the supplied pool only.
        target = _allocate(target, (target>0).astype(float), 11.)
    # Bound fitting cost with a fixed independent sample. Apply to all legal XIs.
    sample = rosters
    base = weights
    if len(rosters) > 50000:
        rng = np.random.default_rng([seed,1701])
        sample = rosters[rng.choice(len(rosters),50000,p=weights)]
        base = np.full(len(sample),1/len(sample))
    delta = np.zeros(len(rows))
    best = np.inf
    for step in range(8):
        w = base*np.exp(delta[sample].sum(1))
        w /= w.sum()
        rate = np.bincount(sample.ravel(), weights=np.repeat(w,11), minlength=len(rows))
        error = float(np.mean(abs(rate-target)))
        if step == 0:
            initial = error
        if error < best:
            best, shift = error, delta.copy()
        delta += .65 * np.clip((target-rate)/np.maximum(.025,rate*(1-rate)),-1,1)
    adjusted = weights*np.exp(shift[rosters].sum(1))
    return adjusted/adjusted.sum(), dict(status="LEGAL_XI_RAKING", fit_rosters=len(sample),
            input_total_pct=observed, conditioned_on_pool=abs(observed-1100)>5,
            initial_fit_mae_pp=initial*100, final_fit_mae_pp=best*100)


def extreme_profile(rows, day, proposal):
    from .extreme_release import select, digest
    model, source = select(artifact("bbl_extremes"), day)
    if day <= model["through"]:
        return None
    profiles = []
    for j,p in enumerate(rows):
        if not p["eligible"]:
            continue
        n, chance = model["players"].get(p["id"],[0,None])
        profiles.append(dict(id=p["id"],name=p["name"],history=n,event_estimate=chance,
                             simulated_p95=float(np.quantile(proposal[:,j],.95))))
    return dict(source=source, model_sha256=digest(model), event=model["event"],through=model["through"],validation=model["validation"],
                matches=model["matches"],players=profiles)


def balance_pairs(sample, c, v, target_c, target_v, conditional, missing_v, bands):
    """Fit unconditional C/VC marginals with distinct positions and conditional vice weights."""
    idx = np.arange(len(sample))
    best = np.inf
    for step in range(6):
        cw = c[sample]
        vw = v[sample]
        cw = np.where((vw.sum(1,keepdims=True)-vw)>0,cw,0)
        cw /= cw.sum(1,keepdims=True)
        vice = np.zeros_like(cw)
        for j in range(11):
            valid = vw.copy()
            if missing_v.any():
                odds = conditional[bands[sample[:,j,None]],bands[sample]]
                valid *= np.where(missing_v[sample],odds,1.)
            valid[idx,j] = 0
            vice += cw[:,j,None]*valid/np.maximum(valid.sum(1,keepdims=True),1e-15)
        pc,pv = [np.bincount(sample.ravel(),weights=w.ravel(),minlength=len(c))/len(sample)
                 for w in (cw,vice)]
        error = float(np.abs(pc-target_c).sum()+np.abs(pv-target_v).sum())
        if step == 0:
            initial = error
        if error < best:
            best, picked = error, (c,v)
        c = c * np.clip(target_c/np.maximum(pc,1e-8),.33,3.)**.8
        v = v * np.clip(target_v/np.maximum(pv,1e-8),.33,3.)**.8
    return picked[0],picked[1], dict(initial_pair_mae_pp=initial*50/len(c),final_pair_mae_pp=best*50/len(c))
