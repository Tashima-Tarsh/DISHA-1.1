"""Fit 50-run or three-wicket events from dated BBL scorecards. No rank targets."""
import hashlib
import json
import sys
from collections import defaultdict, deque
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from check_bbl_snapshot import inventory


def performances(doc):
    info = doc["info"]
    names = info["registry"]["people"]
    rows = {name: [0, 0, 0, 0] for side in info["players"].values() for name in side}
    for innings in doc["innings"]:
        if innings.get("super_over"):
            continue
        for over in innings.get("overs", []):
            for ball in over["deliveries"]:
                bat = rows.setdefault(ball["batter"], [0]*4)
                bowl = rows.setdefault(ball["bowler"], [0]*4)
                bat[0] += ball["runs"]["batter"]
                extras = ball.get("extras", {})
                bat[1] += "wides" not in extras
                bowl[2] += sum(w["kind"] in {"bowled","caught","caught and bowled","lbw","stumped","hit wicket"}
                               for w in ball.get("wickets", []))
                bowl[3] += not ("wides" in extras or "noballs" in extras)
    return {names[k]: v + [int(v[0] >= 50 or v[2] >= 3)] for k,v in rows.items()}


def features(history):
    return [1., len(history)/12, *(np.sum(history, axis=0) / np.array([30,20,2,24,1]) / (2+len(history)))]


def fit(x, y):
    beta = np.zeros(x.shape[1])
    penalty = np.diag([0.] + [2.]*(len(beta)-1))
    for _ in range(15):
        p = 1 / (1 + np.exp(-(x @ beta)))
        beta += np.linalg.solve((x.T * (p * (1-p))) @ x + penalty, x.T @ (y-p) - penalty @ beta)
    return beta


def train(path):
    meta = inventory(path)
    days = defaultdict(list)
    with ZipFile(path) as archive:
        for key, match in meta["matches"].items():
            if not match["balls"]:
                continue
            doc = json.loads(archive.read(key+".json"))
            if len(doc["innings"]) >= 2 and not doc["info"].get("outcome",{}).get("result") == "no result":
                days[match["day"]].append(performances(doc))
    hist = defaultdict(lambda: deque(maxlen=12))
    data = []
    split = sorted(days)[-90]
    for day, matches in sorted(days.items()):
        for match in matches:
            for pid, scores in match.items():
                data.append((day, features(hist[pid]), scores[-1]))
        for match in matches:
            for pid, scores in match.items():
                hist[pid].append(scores)
    x = np.array([r[1] for r in data])
    y = np.array([r[2] for r in data])
    train = np.array([r[0] < split for r in data])
    beta = fit(x[train], y[train])
    p = 1/(1+np.exp(-(x[~train] @ beta)))
    test = y[~train]
    report = dict(start=split, players=int(len(test)), events=int(test.sum()),
                  brier=float(np.mean((test-p)**2)), baseline_brier=float(np.mean((test-y[train].mean())**2)),
                  highest_decile_event_rate=float(test[np.argsort(p)[-len(test)//10:]].mean()))
    if report['brier'] >= report['baseline_brier']:
        raise ValueError(f"Candidate failed chronological baseline {report}")
    beta = fit(x,y)
    scores = {pid: [len(h), round(float(1/(1+np.exp(-np.dot(features(h), beta)))),6)] for pid,h in hist.items()}
    return dict(through=max(days), matches=sum(map(len,days.values())), sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                event="50+ runs or 3+ bowling wickets", validation=report, players=scores)


if __name__ == "__main__":
    print(json.dumps(train(Path(sys.argv[1])),sort_keys=True,separators=(",",":"),allow_nan=False))
