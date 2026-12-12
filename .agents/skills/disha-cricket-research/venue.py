"""Bounded, read-only first-innings benchmark using repository Cricsheet files."""
import hashlib
import json
import math
import time
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[3] / "data/cricsheet/t20s_female"


def run():
    start = time.monotonic()
    rows, digest = [], hashlib.sha256()
    for path in sorted(ROOT.glob("*.json")):
        if time.monotonic() - start > 300:
            raise TimeoutError("Five-minute budget exhausted")
        raw = path.read_bytes()
        digest.update(hashlib.sha256(raw).digest())
        match = json.loads(raw)
        info = match["info"]
        if (info["gender"] != "female" or info["match_type"] not in ("IT20", "T20")
                or info["overs"] != 20 or info.get("balls_per_over") != 6
                or not info.get("venue") or not match.get("innings")):
            continue
        innings = match["innings"][0]
        deliveries = [d for over in innings["overs"] for d in over["deliveries"]]
        legal = sum(not ({"wides", "noballs"} & set(d.get("extras", {}))) for d in deliveries)
        if legal != 120 or innings.get("penalty_runs"):
            continue
        score = sum(d["runs"]["total"] for d in deliveries)
        day = date.fromisoformat(info["dates"][0])
        created = date.fromisoformat(match["meta"]["created"])
        rows.append((day, max(day, created), path.stem, info["venue"], score))
    days = sorted({r[0] for r in rows})
    if len(days) < 30 or len({r[2] for r in rows}) != len(rows):
        raise ValueError("Insufficient distinct dates or duplicate matches")
    v, t = days[len(days)*7//10], days[len(days)*85//100]
    train = [r for r in rows if r[1] < v]
    val = [r for r in rows if v <= r[0] < t and r[1] < t]
    test = [r for r in rows if t <= r[0]]
    if min(map(len, (train, val, test))) < 10:
        raise ValueError("Insufficient chronological support")
    global_mean = fmean(r[-1] for r in train)
    venues = defaultdict(list)
    for row in train:
        venues[row[3]].append(row[-1])

    def mae(sample, local):
        def estimate(venue):
            scores = venues.get(venue, [])
            return (sum(scores) + 10 * global_mean) / (len(scores) + 10) if local else global_mean
        result = fmean(abs(r[-1] - estimate(r[3])) for r in sample)
        if not math.isfinite(result):
            raise ValueError("Invalid score")
        return round(result, 4)

    base, candidate = mae(val, False), mae(val, True)
    selected = candidate < base
    print(json.dumps(dict(cohort="women T20, full 120 legal balls only",
        sha256=digest.hexdigest(), split_dates=[str(v), str(t)],
        counts=list(map(len, (train, val, test))), validation_mae=[base, candidate],
        selected="venue" if selected else "global", test_mae=[mae(test, False), mae(test, selected)],
        seconds=round(time.monotonic()-start, 3), limitations="Snapshot revisions may postdate matches. No promotion.")))


if __name__ == "__main__":
    run()
