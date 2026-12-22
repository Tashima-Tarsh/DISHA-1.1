"""Ball-by-ball player rating composite (books: Wigmore&Wild phase/base-rates,
Silver base-rates+calibration).

Rating = weighted sum of EMPIRICAL components, weights explicit/configurable
(never claimed optimal):
  - lifecycle scoring/dismissal rates by balls-faced bucket (fitted archive)
  - recent form (last-5/last-10, strictly prior dates)
  - venue scoring environment (runs/ball at venue vs global)
Components are reported individually so the composite can be audited;
missing component -> None and weight renormalised over available ones.
"""
from collections import defaultdict

DEFAULT_WEIGHTS = {"scoring_rate_z": 0.4, "dismissal_resistance_z": 0.2,
                   "form_z": 0.25, "venue_z": 0.15}


def _z(value, values):
    xs = [v for v in values if v is not None]
    if value is None or len(xs) < 2:
        return None
    import statistics
    sd = statistics.pstdev(xs)
    return (value - statistics.mean(xs)) / sd if sd else 0.0


def rate_players(lifecycle, form_by_player, venue_runs_per_ball=None, *, weights=None):
    """lifecycle: fit_batting_lifecycle() output; form_by_player: {pid: form_windows() out}."""
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    buckets = lifecycle.get("buckets", {})
    scoring = {}
    for pid, form in form_by_player.items():
        b = form.get("dominant_bucket") if isinstance(form, dict) else None
        bk = buckets.get(b) if b else None
        scoring[pid] = bk["runs_per_ball_shrunk"] if bk else None
    dismiss = {}
    for pid, form in form_by_player.items():
        b = form.get("dominant_bucket") if isinstance(form, dict) else None
        bk = buckets.get(b) if b else None
        dismiss[pid] = bk["dismissal_rate_shrunk"] if bk else None
    form_vals = {pid: (form.get("last_10_mean") if isinstance(form, dict) else None) for pid, form in form_by_player.items()}
    ratings = {}
    for pid in form_by_player:
        comp = {
            "scoring_rate_z": _z(scoring[pid], scoring.values()),
            "dismissal_resistance_z": _z(-dismiss[pid] if dismiss[pid] is not None else None,
                                          [-v for v in dismiss.values() if v is not None]),
            "form_z": _z(form_vals[pid], form_vals.values()),
            "venue_z": _z(venue_runs_per_ball, [venue_runs_per_ball]) if venue_runs_per_ball else None,
        }
        avail = {k: v for k, v in comp.items() if v is not None}
        tw = sum(w[k] for k in avail)
        rating = sum(w[k] * v for k, v in avail.items()) / tw if tw else None
        ratings[pid] = {"rating": rating, "components": comp, "weights_used": {k: w[k] for k in avail},
                        "status": "EMPIRICAL_COMPOSITE_WEIGHTS_CONFIGURABLE_NOT_LEARNED_OPTIMAL"}
    return {"ratings": ratings, "weights": w}


def dominant_bucket_from_balls_faced(balls_faced):
    if balls_faced is None: return None
    if balls_faced <= 5: return "1-5"
    if balls_faced <= 10: return "6-10"
    if balls_faced <= 20: return "11-20"
    if balls_faced <= 30: return "21-30"
    return "31+"
