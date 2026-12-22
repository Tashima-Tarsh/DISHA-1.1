"""Trump C/VC selection from joint ball-by-ball simulation (Brown GPP + Lewis
mispricing): rank ordered captain/vice pairs by JOINT ceiling per ownership.

For every ordered pair (c, v): joint_ceiling = P(both >= their P90 in same
trajectory); score = joint_ceiling / modelled ownership mass (captain_own +
vice_own). Ownership must be supplied and is labelled MODELLED unless the
caller passes observed=True with a provenance string. Ball-by-ball samples
come from the simulator (rows = trajectories).
"""
import numpy as np
from .joint_statistics import _validate


def rank_trump_cvc(player_ids, samples, *, modelled_ownership, captain_ownership=None,
                   vice_ownership=None, observed=False, provenance="", top_n=10, lineup=None):
    ids, x = _validate(player_ids, samples)
    idx = {p: i for i, p in enumerate(ids)}
    pool = list(lineup) if lineup else ids
    if any(p not in idx for p in pool) or len(pool) < 2:
        raise ValueError("lineup must be >=2 pool players")
    own = modelled_ownership
    if set(own) != set(ids):
        raise ValueError("ownership required for every pool player")
    co = captain_ownership or own
    vo = vice_ownership or own
    thr = np.quantile(x, 0.9, axis=0)
    hits = x >= thr
    ranked = []
    for c in pool:
        for v in pool:
            if c == v: continue
            joint = float(np.mean(hits[:, idx[c]] & hits[:, idx[v]]))
            own_mass = float(co[c]) + float(vo[v])
            score = joint / own_mass if own_mass > 0 else None
            ranked.append({"captain": c, "vice_captain": v, "joint_p90_probability": joint,
                           "captain_ownership": float(co[c]), "vice_ownership": float(vo[v]),
                           "trump_score": score})
    ranked.sort(key=lambda r: (r["trump_score"] is None, -(r["trump_score"] or 0)))
    return {"pairs": ranked[:top_n], "evaluated": len(ranked),
            "ownership_source": "OBSERVED" if observed else "MODELLED_ASSUMPTION_NOT_OBSERVED",
            "provenance": provenance if observed else "modelled - replace with observed contest snapshot for live use",
            "method": "joint P90 exceedance (same trajectory) / ownership mass; ball-by-ball simulation samples"}
