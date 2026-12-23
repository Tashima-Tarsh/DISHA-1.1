"""Fail-closed player identity and model-coverage preflight."""
from __future__ import annotations

from .evidence import HistoricalEvidence


def preflight(players, *, evidence: HistoricalEvidence, registry, model, allow_population_prior=False):
    """Resolve historical identities, then verify canonical registry membership."""
    resolved = []
    for player in players:
        name = player["name"]
        pid = player.get("id")
        if pid is None:
            from .evidence import normalized
            matches = [pid for pid, row in registry.by_id.items()
                       if row["name"].casefold() == name.casefold()]
            if len(matches) > 1:
                raise ValueError("ambiguous identity: " + name)
            if matches:
                pid = matches[0]
            else:
                key = normalized(name)
                candidates = evidence.data["aliases"].get(key, [])
                if not candidates and len(key.split()) > 1:
                    words = key.split()
                    candidates = evidence.data["aliases"].get(words[0][0] + " " + words[-1], [])
                if len(candidates) > 1:
                    raise ValueError("ambiguous identity: " + name)
                pid = candidates[0] if candidates else None
        if pid is not None:
            registry.resolve(cricsheet_id=pid, expected_name=name)
        resolved.append({**player, **evidence.resolve(name, pid, registry_ids=registry.by_id)})
        if resolved[-1]["id"] not in registry.by_id:
            raise ValueError("unresolved identity: " + name)
    by_id = {p["id"] for p in resolved}
    if len(by_id) != len(players):
        raise ValueError("Resolved playing XIs must contain unique canonical identities")
    without_observations = by_id - evidence.data["players"].keys()
    if without_observations and not allow_population_prior:
        raise ValueError("Missing historical player coverage: " + ", ".join(sorted(without_observations)))
    missing = sorted(pid for pid in by_id
                     if "batter=" + pid not in model.index or "bowler=" + pid not in model.index)
    if missing and not allow_population_prior:
        raise ValueError("Missing historical player coverage: " + ", ".join(missing))
    return {"players": resolved, "resolved_ids": by_id,
            "without_historical_observations": sorted(without_observations),
            "model_covered": True}
