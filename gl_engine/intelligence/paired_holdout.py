"""Paired chronological development replay. No promotion or final test access."""
import argparse
from collections import defaultdict, Counter
from datetime import date
import hashlib
import json
from pathlib import Path
import numpy as np
from gl_engine.ball_simulator import BallByBallGenerativeSimulator
from .warehouse import CricketEvidenceWarehouse
from .warehouse_conditional import WarehouseConditionalModel
from .replay import participants, prior, observed
from .delivery import _eligible, PHASES


def digest(data):
    return hashlib.sha256(data).hexdigest()


def evaluate(root, name, draws=32, limit=12):
    gender = "female" if name in ("wpl", "wbb") or name.endswith("_female") else "male"
    fmt = "ODI" if name.startswith("odis") else "T20"
    days, hashes = {}, {}
    for path in sorted((root / name).glob("*.json")):
        raw = path.read_bytes()
        doc = json.loads(raw)
        if not _eligible(doc["info"], gender, fmt) or not doc["meta"].get("created"):
            continue
        days[path] = min(doc["info"]["dates"])
        hashes[path] = digest(raw)
    dates = sorted(set(days.values()))
    if len(dates) < 30:
        return dict(status="INSUFFICIENT_EVIDENCE", dates=len(dates))
    start, reserve = dates[len(dates)*6//10], dates[len(dates)*8//10]
    cutoff = date.fromisoformat(start)
    warehouse = CricketEvidenceWarehouse()
    positions, workload = defaultdict(list), Counter()
    priors = []
    pool = []
    excluded = Counter()
    for path, day in sorted(days.items(), key=lambda t: (t[1], t[0])):
        if day >= reserve:
            continue
        raw = path.read_bytes()
        if digest(raw) != hashes[path]:
            raise RuntimeError("Archive changed")
        doc = json.loads(raw)
        info = doc["info"]
        if day < start:
            if max(max(info["dates"]), doc["meta"]["created"]) >= start:
                excluded["unavailable_at_cutoff"] += 1
                continue
            prior(doc, positions, workload, cutoff)
            priors.append((path.stem, doc))
            continue
        try:
            innings = doc["innings"]
            sides, teams, attacks = participants(info, positions, workload)
            if [i["team"] for i in innings] != sides or info.get("outcome", {}).get("result"):
                raise ValueError("incomplete_or_tied")
            actual = [observed(i) for i in innings]
            for j, x in enumerate(actual):
                if x["legal_balls"] > info["overs"]*6 or (
                        x["legal_balls"] < info["overs"]*6 and x["wickets"] != 10
                        and not (j and x["runs"] > actual[0]["runs"])):
                    raise ValueError("unsupported_length")
            pool.append((path, teams, attacks, actual))
        except (KeyError, ValueError) as exc:
            excluded[str(exc)] += 1
    result = dict(status="RESEARCH_ONLY", cutoff=start, reserved_from=reserve,
                  training_matches=len(priors), eligible=len(pool), excluded=excluded,
                  archive_hashes={p.stem: h for p,h in hashes.items() if days[p] < reserve},
                  draws=draws, rows=[], promotion=False)
    if not pool or len(priors) < 10:
        result["status"] = "INSUFFICIENT_EVIDENCE"
        return result
    warehouse.ingest(name, priors)
    evidence = warehouse.retrieve(cutoff=cutoff)["players"]
    models = {}
    for phase in PHASES:
        counts = sum((np.asarray(p["batting"]["events"][phase]) for p in evidence.values()
                      if phase in p["batting"].get("events", {})), np.zeros(9))
        if counts.sum() < 100:
            result["status"] = "INSUFFICIENT_EVIDENCE"
            return result
        models[phase] = [WarehouseConditionalModel(data, counts, match_format=fmt)
                         for data in ({}, evidence)]
    for ix in np.linspace(0, len(pool)-1, min(limit,len(pool)), dtype=int):
        path, teams, attacks, actual = pool[ix]
        seed = int(digest(path.stem.encode())[:8],16)
        row = dict(match=path.stem, day=days[path], seed=seed, actual=actual,
                   batting=teams, bowling=attacks)
        for idx, label in enumerate(("baseline","candidate")):
            def model(*, phase, **kwargs):
                return models[phase][idx](phase=phase, **kwargs)
            sim = BallByBallGenerativeSimulator(seed=seed, delivery_model=model, match_format=fmt)
            output = sim.simulate_match_samples(*teams,n_sims=draws,
                       bowling_attack_a=attacks[0],bowling_attack_b=attacks[1])
            row[label] = {k:[[x[k] for x in trace] for trace in output["traces"]]
                          for k in ("runs","wickets","legal_balls")}
        result["rows"].append(row)
    result["summary"] = summarize(result["rows"])
    return result


def summarize(rows):
    summary = {}
    for metric in ("runs","wickets","legal_balls"):
        actual = np.array([[i[metric] for i in r["actual"]] for r in rows])
        errs = {}
        summary[metric] = {}
        for label in ("baseline","candidate"):
            values = np.array([r[label][metric] for r in rows])
            e = values.mean(axis=1)-actual
            errs[label] = abs(e).mean(axis=1)
            lo, hi = np.quantile(values,[.05,.95],axis=1)
            summary[metric][label] = dict(mae=float(abs(e).mean()), bias=float(e.mean()),
                       rmse=float(np.sqrt((e**2).mean())), coverage90=float(((lo<=actual)&(hi>=actual)).mean()))
        delta = errs["candidate"]-errs["baseline"]
        boot = np.random.default_rng(42).choice(delta,(2000,len(rows))).mean(axis=1)
        summary[metric]["paired_mae_delta_ci95"] = np.quantile(boot,[.025,.975]).tolist() if len(rows)>1 else None
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root",type=Path)
    parser.add_argument("output",type=Path)
    parser.add_argument("--sources",nargs="+",default="bbl wbb wpl ilt ipl t20s_female t20s_male odis_female odis_male".split())
    parser.add_argument("--draws",type=int,default=32)
    args = parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    for name in args.sources:
        path = args.output/(name+".json")
        if path.exists():
            raise FileExistsError(path)
        record = evaluate(args.root,name,args.draws)
        data = json.dumps(record,allow_nan=False,sort_keys=True).encode()
        with path.open("xb") as f:
            f.write(data)
        print(name,record["status"],len(record.get("rows",[])),digest(data),record.get("summary",{}).get("runs"),flush=True)
