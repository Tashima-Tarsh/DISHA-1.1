"""Trump C/VC selection from joint ball-by-ball simulation (Brown GPP + Lewis
mispricing): rank ordered captain/vice pairs by JOINT ceiling per JOINT pair
ownership P(C, VC).

Uses exact conditional pair ownership when supplied (`observed_pair_ownership`),
or multiplicative lift `P(C) * P(VC) * corr_lift` fitted from 18 clean Hero11
Grand League PDFs (4.45M real teams), replacing the old additive `co[c] + vo[v]`
proxy that unfairly penalized elite high-C anchors paired with low-VC ceilings
(e.g., M Kapp 17.50% C x C Tryon 1.13% VC = 0.24% real joint share, rarer than
N Sharma 1.43% C x S Verma 14.37% VC = 0.27%).
"""
import numpy as np
from .cvc_portfolio_guard import estimate_joint_cvc_probability
from .joint_statistics import _validate


def rank_trump_cvc(player_ids, samples, *, modelled_ownership, captain_ownership=None,
                   vice_ownership=None, observed_pair_ownership=None,
                   ownership_mode="joint", observed=False, provenance="",
                   top_n=10, lineup=None):
    if ownership_mode not in ("joint", "additive"):
        raise ValueError("ownership_mode must be 'joint' or 'additive'")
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
    pair_obs = observed_pair_ownership or {}
    thr = np.quantile(x, 0.9, axis=0)
    hits = x >= thr
    ranked = []
    for c in pool:
        for v in pool:
            if c == v:
                continue
            joint = float(np.mean(hits[:, idx[c]] & hits[:, idx[v]]))
            obs_p = pair_obs.get((c, v))
            jp_info = estimate_joint_cvc_probability(
                float(co[c]), float(vo[v]), observed_pair_prob=obs_p,
            )
            denom = jp_info["joint_probability"] if ownership_mode == "joint" else jp_info["additive_mass"]
            score = joint / denom if denom > 0 else None
            ranked.append({
                "captain": c,
                "vice_captain": v,
                "joint_p90_probability": joint,
                "captain_ownership": float(co[c]),
                "vice_ownership": float(vo[v]),
                "joint_own_probability": jp_info["joint_probability"],
                "additive_own_mass": jp_info["additive_mass"],
                "crowding_tier": jp_info["crowding_tier"],
                "trump_score": score,
            })
    ranked.sort(key=lambda r: (r["trump_score"] is None, -(r["trump_score"] or 0)))
    return {
        "pairs": ranked[:top_n],
        "evaluated": len(ranked),
        "ownership_mode": ownership_mode,
        "ownership_source": "OBSERVED" if (observed or pair_obs) else "MODELLED_ASSUMPTION_NOT_OBSERVED",
        "provenance": provenance if observed else "modelled - replace with observed contest snapshot for live use",
        "method": (
            "joint P90 exceedance (same trajectory) / joint pair ownership P(C, VC); "
            "ball-by-ball simulation samples"
            if ownership_mode == "joint"
            else "legacy additive ownership mass (deprecated)"
        ),
    }
