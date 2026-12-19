"""Replay a frozen nine-event model against raw Cricsheet scorecards.

Run with python -m gl_engine.intelligence.replay MODEL ARCHIVE OUTPUT EVENT.
Retrospective mode reuses the recorded test partition, never an independent test.
"""
import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np

from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from .delivery import DeliveryModel, _documents, _eligible, save_json


def participants(info, positions, workload):
    """Ignore scorecard listing order. Rank by prior appearances and legal balls."""
    toss = info["toss"]
    sides = sorted(info["players"])
    if len(sides) != 2 or toss["winner"] not in sides or toss["decision"] not in ("field", "bat"):
        raise ValueError("Invalid toss")
    if (sides[0] == toss["winner"]) != (toss["decision"] == "bat"):
        sides.reverse()
    teams, attacks = [], []
    for team in sides:
        ids = [info["registry"]["people"][name] for name in info["players"][team]]
        if len(set(ids)) != 11 or len(ids) != 11 or not all(ids):
            raise ValueError("Missing unique XI")
        ids.sort(key=lambda pid: (np.mean(positions[pid]) if positions.get(pid) else 12, pid))
        bowlers = sorted((pid for pid in ids if workload[pid]), key=lambda p: (-workload[p], p))
        if len(bowlers) < 5:
            raise ValueError("Insufficient historical bowlers")
        teams.append([{"id": pid} for pid in ids])
        attacks.append([{"id": pid} for pid in bowlers[:5]])
    return sides, teams, attacks


def observed(innings):
    runs = sum(innings.get("penalty_runs", {}).values())
    wickets = legal = 0
    for over in innings["overs"]:
        for row in over["deliveries"]:
            runs += row["runs"]["total"]
            wickets += sum(w["kind"] not in ("retired hurt", "retired not out") for w in row.get("wickets", []))
            legal += not ({"wides", "noballs"} & row.get("extras", {}).keys())
    return {"runs": runs, "wickets": wickets, "legal_balls": legal}


def prior(doc, positions, workload, cutoff):
    created = doc.get("meta", {}).get("created")
    if not created or date.fromisoformat(created) >= cutoff or any(
            date.fromisoformat(day) >= cutoff for day in doc["info"]["dates"]):
        raise ValueError("Prior scorecard unavailable before cutoff")
    people = doc["info"]["registry"]["people"]
    for innings in doc["innings"]:
        if innings.get("super_over"):
            continue
        seen = set()
        for over in innings["overs"]:
            for row in over["deliveries"]:
                for key in ("batter", "non_striker"):
                    pid = people[row[key]]
                    if pid not in seen:
                        seen.add(pid)
                        positions[pid].append(len(seen))
                if not ({"wides", "noballs"} & row.get("extras", {}).keys()):
                    workload[people[row["bowler"]]] += 1


def replay(model_path, archive, output, event, *, seed=42, draws=1000, retrospective=False):
    if type(draws) is not int or not 1000 <= draws <= 100000:
        raise ValueError("Require 1000 to 100000 draws and review reported Monte Carlo errors")
    raw = Path(model_path).read_bytes()
    model = DeliveryModel(json.loads(raw))
    fmt, artifact = model.match_format, model.artifact
    cutoff = date.fromisoformat(artifact["calibration_end" if retrospective else "as_of"])
    positions, workload = defaultdict(list), Counter()
    matches, seen, excluded = [], set(), Counter()
    digest = hashlib.sha256()
    for mid, data in _documents(archive):
        doc = json.loads(data)
        info = doc["info"]
        if info.get("event", {}).get("name") != event or not _eligible(info, artifact["gender"], fmt):
            continue
        if mid in seen:
            raise ValueError("Duplicate match ID")
        seen.add(mid)
        digest.update(mid.encode() + b"\0" + hashlib.sha256(data).digest())
        dates = [date.fromisoformat(d) for d in info["dates"]]
        if max(dates) < cutoff:
            created = doc.get("meta", {}).get("created")
            if not created or date.fromisoformat(created) >= cutoff:
                excluded["late or undated prior scorecard"] += 1
                continue
            prior(doc, positions, workload, cutoff)
        elif min(dates) > cutoff:
            matches.append((min(dates), mid, data))
        else:
            excluded["cutoff boundary"] += 1
    if not matches:
        raise ValueError("No matches beyond cutoff")
    source = hashlib.sha256()
    package = Path(__file__).parents[1]
    for name in ("intelligence/replay.py", "intelligence/delivery.py", "intelligence/models.py",
                 "ball_simulator.py", "official_scoring.py", "evidence_scoring.py"):
        source.update((package / name).read_bytes())
    protocol = dict(model_sha256=hashlib.sha256(raw).hexdigest(), archive_sha256=digest.hexdigest(),
                    code_sha256=source.hexdigest(), event=event, cutoff=str(cutoff), draws=draws,
                    seed=seed, retrospective=retrospective, promotion=False, format=fmt)
    root = Path(output) / hashlib.sha256(json.dumps(protocol, sort_keys=True).encode()).hexdigest()
    results = []
    for day, mid, data in sorted(matches):
        key = hashlib.sha256(f"{seed}:{mid}".encode()).hexdigest()
        path = root / (key + ".json")
        if path.exists():
            record = json.loads(path.read_bytes())
            if record["match_id"] != mid or record["protocol"] != protocol:
                raise ValueError("Checkpoint mismatch")
            results.append(record)
            continue
        doc = json.loads(data)
        info = doc["info"]
        innings = [i for i in doc["innings"] if not i.get("super_over")]
        if len(innings) != 2 or info["outcome"].get("result") == "no result":
            excluded["incomplete"] += 1
            continue
        try:
            sides, teams, attacks = participants(info, positions, workload)
            model.require_coverage([p["id"] for t in teams for p in t], [p["id"] for a in attacks for p in a])
        except ValueError as exc:
            excluded[str(exc).split(":")[0]] += 1
            continue
        if sides != [i["team"] for i in innings]:
            raise ValueError("Scorecard contradicts toss")
        simulator = BallByBallGenerativeSimulator(seed=int(key[:16], 16), delivery_model=model,
                                                  match_format=fmt, venue=info.get("venue"))
        traces = simulator.simulate_match_samples(*teams, n_sims=draws, bowling_attack_a=attacks[0],
                                                  bowling_attack_b=attacks[1])["traces"]
        scores = []
        for index, inning in enumerate(innings):
            metrics = {}
            for field, actual in observed(inning).items():
                values = np.array([trace[index][field] for trace in traces])
                metrics[field] = dict(actual=actual, mean=float(values.mean()),
                                      mcse=float(values.std(ddof=1) / np.sqrt(draws)),
                                      interval90=np.quantile(values, [.05, .95]).tolist())
            scores.append(metrics)
        record = dict(protocol=protocol, match_id=mid, date=str(day), innings=scores)
        save_json(path, record)
        results.append(record)
    mae = {field: float(np.mean([abs(s[field]["mean"] - s[field]["actual"])
                                for r in results for s in r["innings"]]))
           for field in ("runs", "wickets", "legal_balls")} if results else None
    summary = dict(protocol=protocol, matches=len(results), excluded=dict(excluded), mae=mae)
    if not (root / "manifest.json").exists():
        save_json(root / "manifest.json", summary)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("model_path", "archive", "output", "event"):
        parser.add_argument(name)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--draws", type=int, default=1000)
    parser.add_argument("--retrospective", action="store_true")
    print(json.dumps(replay(**vars(parser.parse_args())), allow_nan=False))
