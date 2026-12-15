"""Cutoff-safe BBL player/venue evidence binding for research simulation."""
from collections import defaultdict
from datetime import date
import hashlib
import json

import numpy as np

from .delivery import OUTCOMES, format_phase


def _phase_counts():
    return {"batting": defaultdict(lambda: np.zeros(len(OUTCOMES), dtype=float)),
            "bowling": defaultdict(lambda: np.zeros(len(OUTCOMES), dtype=float))}


def _outcome(row):
    extras = row.get("extras", {})
    runs = row["runs"]
    if extras.get("noballs"):
        return "NO_BALL"
    if extras.get("wides"):
        return "WIDE"
    if row.get("wickets") or extras or row["runs"].get("non_boundary"):
        return None
    return str(runs["batter"])


def build_evidence(match_index, deliveries, *, before):
    """Build only strictly pre-cutoff, canonical men's BBL phase histories."""
    if not isinstance(before, date):
        raise TypeError("Historical cutoff must be a date")
    seen = {}
    for match in match_index:
        if date.fromisoformat(match["date"]) >= before:
            continue
        if match.get("gender", "male") != "male":
            raise ValueError("Women's matches are outside BBL scope")
        if match["match_id"] in seen and seen[match["match_id"]] != match["sha256"]:
            raise ValueError("Conflicting historical scorecard")
        seen[match["match_id"]] = match["sha256"]
    if not seen:
        raise ValueError("No men's BBL evidence before cutoff")
    players = defaultdict(_phase_counts)
    venue_counts = defaultdict(lambda: defaultdict(int))
    matches = defaultdict(set)
    included = 0
    for row in deliveries:
        if row["match_id"] not in seen or row.get("super_over"):
            continue
        outcome = _outcome(row)
        if outcome not in OUTCOMES:
            continue
        if not row.get("batter_id") or not row.get("bowler_id"):
            raise ValueError("Canonical identity missing")
        phase = row.get("powerplay") or format_phase(row["over"], "T20")
        batter, bowler = row["batter_id"], row["bowler_id"]
        players[batter]["batting"][phase][OUTCOMES.index(outcome)] += 1
        players[bowler]["bowling"][phase][OUTCOMES.index(outcome)] += 1
        venue_counts[row["venue"]][phase] += 1
        matches[batter].add(row["match_id"])
        matches[bowler].add(row["match_id"])
        included += 1
    return {"status": "OBSERVED_BBL_RESEARCH_EVIDENCE_NOT_CERTIFIED",
            "cutoff": before.isoformat(), "matches": len(seen), "included_deliveries": included,
            "archive_sha256": hashlib.sha256(json.dumps(seen, sort_keys=True).encode()).hexdigest(),
            "players": {pid: {"matches": len(matches[pid]), "history_used": True,
                              "batting": {phase: values.tolist() for phase, values in stats["batting"].items()},
                              "bowling": {phase: values.tolist() for phase, values in stats["bowling"].items()}}
                        for pid, stats in players.items()},
            "venues": dict(venue_counts)}


class BblEvidenceModel:
    """Observed-history research adapter, not a qualified conditional model."""
    match_format = "T20"

    def __init__(self, evidence, global_probabilities, *, strength=80):
        p = np.asarray(global_probabilities, dtype=float)
        if p.shape != (len(OUTCOMES),) or not np.isfinite(p).all() or (p < 0).any() or p.sum() <= 0:
            raise ValueError("Invalid prior")
        self.prior = p / p.sum()
        self.evidence = evidence
        self.strength = strength
        self.last_evidence = {}

    def __call__(self, *, batter_id, bowler_id, phase, free_hit=False, **context):
        player = self.evidence["players"].get(batter_id)
        self.last_evidence = {"batter_id": batter_id, "history_used": bool(player),
                              "fallback": not bool(player), "matches": player["matches"] if player else 0}
        if not player:
            p = self.prior.copy()
        else:
            events = player["batting"].get(phase)
            if events is None:
                p = self.prior.copy()
                self.last_evidence["fallback"] = True
                self.last_evidence["fallback_reason"] = "NO_OBSERVED_PHASE_EVIDENCE"
            else:
                x = np.asarray(events, dtype=float)
                p = (x + self.strength * self.prior) / (x.sum() + self.strength)
        if free_hit:
            p[OUTCOMES.index("WICKET")] = 0
        if p.sum() <= 0:
            raise ValueError("No admissible delivery probability")
        return p / p.sum()

    def require_histories(self, player_ids):
        missing = sorted(set(player_ids) - set(self.evidence["players"]))
        if missing:
            raise ValueError("Missing BBL player history: " + ",".join(missing))
