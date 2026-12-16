"""ILT20-only observed fielding evidence for the existing simulator.

Fielder selection is empirical/shrunk research evidence. Unknown direct-run-out
attribution remains unavailable; it is never inferred from fielder identity.
"""
from collections import Counter, defaultdict

import numpy as np

from .delivery import _documents, _eligible, format_phase
from .event_model import DISMISSALS, ShrunkDismissalModel, extract_event


def fit_ilt20_fielding(source, *, before, archive_sha256=None, expected_event_name="International League T20"):
    import json
    import hashlib
    global_counts = Counter()
    phase_counts = defaultdict(Counter)
    fielders = Counter()
    run_out = Counter()
    matches = set()
    digest = hashlib.sha256()
    for match_id, raw in _documents(source):
        document = json.loads(raw)
        info = document.get("info", {})
        if info.get("event", {}).get("name") != expected_event_name or not _eligible(info, "male", "T20"):
            continue
        if not info.get("dates") or max(info["dates"]) >= before:
            continue
        created = document.get("meta", {}).get("created")
        if created and created >= before:
            continue
        if match_id in matches:
            raise ValueError("Duplicate ILT20 match ID")
        matches.add(match_id)
        digest.update(match_id.encode() + b"\0" + hashlib.sha256(raw).digest())
        registry = info["registry"]["people"]
        for innings in document.get("innings", []):
            if innings.get("super_over"):
                continue
            for over in innings.get("overs", []):
                phase = format_phase(over["over"], "T20")
                for row in over.get("deliveries", []):
                    event = extract_event(row, registry)
                    if not event["supported"]:
                        continue
                    for dismissal in event["dismissals"]:
                        kind = dismissal["kind"]
                        global_counts[kind] += 1
                        phase_counts[phase, None][kind] += 1
                        if kind == "caught":
                            for fielder in dismissal["fielders"]:
                                fielders[fielder["id"]] += 1
                        if kind == "run out":
                            for fielder in dismissal["fielders"]:
                                run_out[fielder.get("role") or "unreported"] += 1
    if not matches or not global_counts or not fielders:
        raise ValueError("Insufficient pre-cutoff ILT20 fielding evidence")
    if archive_sha256 is not None and digest.hexdigest() != archive_sha256:
        raise ValueError("ILT20 source archive checksum mismatch")
    return {"matches": len(matches), "before": before, "source_sha256": digest.hexdigest(),
            "dismissal_counts": global_counts, "phase_counts": phase_counts,
            "fielders": fielders, "run_out": run_out}


def build_models(evidence, *, strength=40.0, rng=None):
    dismissal = ShrunkDismissalModel(evidence["dismissal_counts"], evidence["phase_counts"], strength=strength)
    # The event model normalizes over all wickets; simulator consumes the conditional
    # distribution after a sampled dismissal. This is explicit empirical research.
    fielders = evidence["fielders"]
    rng = rng or np.random.default_rng(42)
    total = sum(fielders.values())
    probabilities = {pid: (fielders[pid] + 1) / (total + len(fielders)) for pid in fielders}

    def fielding(request):
        if request.dismissal == "stumped":
            return request.wicketkeeper
        if request.dismissal == "run out":
            # Only observed indirect credit is supported by this aggregate. Direct
            # run-out attribution is unverified and omitted, not guessed.
            return None
        eligible_xi = getattr(request, "fielding_xi", None) or request.fielding_team
        eligible = [(pid, probability) for pid, probability in probabilities.items() if pid in eligible_xi]
        if not eligible:
            return None
        ids = [pid for pid, _ in eligible]
        weights = np.asarray([weight for _, weight in eligible], dtype=float)
        weights /= weights.sum()
        return str(rng.choice(ids, p=weights))

    return dismissal, fielding, {"matches": evidence["matches"], "fielding_model": "EMPIRICAL_CATCHER_FREQUENCY_SHRUNK_RESEARCH",
                                  "run_out_directness": "UNREPORTED_OR_INDIRECT_ONLY_NOT_INFERRED",
                                  "fielding_calibration": "NOT_INDEPENDENTLY_QUALIFIED"}
