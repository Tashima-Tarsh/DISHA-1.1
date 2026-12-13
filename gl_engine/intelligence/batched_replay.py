"""Bounded, reproducible batch execution for frozen historical research inputs.

This runs the existing nine-event simulator; it does not certify a model, XI,
fantasy scorer, contest field, or production readiness.
"""
import fcntl
import hashlib
import json
import os
import resource
import tempfile
import time
from pathlib import Path

import numpy as np

from ..ball_simulator import BallByBallGenerativeSimulator
from .delivery import load_model
from .population_prior import PopulationColdStart


def _publish(path, writer):
    """Publish a complete file atomically without replacing existing evidence."""
    descriptor, temporary = tempfile.mkstemp(prefix=".pending-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            writer(stream)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def _new_json(path, data):
    encoded = (json.dumps(data, indent=2, allow_nan=False) + "\n").encode()
    _publish(path, lambda stream: stream.write(encoded))


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _locked_read(path):
    with path.open("r") as stream:
        fcntl.flock(stream, fcntl.LOCK_SH)
        return json.load(stream)


def _inputs(source_path, model_path):
    source = json.loads(Path(source_path).read_bytes())
    report = source["report"]
    if report["xi_evidence"] != "CALLER_SUPPLIED_NOT_INDEPENDENTLY_VERIFIED":
        raise ValueError("This runner accepts only the frozen unconfirmed historical fixture")
    if report["population_fallback"]["status"] != "EMPIRICAL_POPULATION_FALLBACK_RESEARCH_ONLY":
        raise ValueError("Recorded research-only population fallback required")
    players = report["players"]
    sides = [[{"id": p["id"], "name": p["name"]} for p in players if p["side"] == side]
             for side in ("A", "B")]
    if any(len(side) != 11 for side in sides):
        raise ValueError("Two complete historical XIs required")
    opportunities = report["opportunity_estimates"]
    attacks = []
    for side, key in zip(sides, ("A", "B")):
        names = {p["id"]: p["name"] for p in side}
        attacks.append([{"id": pid, "name": names[pid]}
                        for pid in opportunities[key]["bowler_ids"]])
        opportunities[key]["batting_logits"] = np.asarray(opportunities[key]["batting_logits"])
    return report, sides, attacks, opportunities


def execute(source_path, model_path, output, *, total=300000, batch_size=100000, seed=20261211, code_revision=None):
    started = time.perf_counter()
    if code_revision is None:
        raise ValueError("An immutable code revision is required for resumable research")
    if type(total) is not int or not 1 <= total <= 1000000:
        raise ValueError("Total must be an integer in [1, 1000000]")
    if type(batch_size) is not int or not 1 <= batch_size <= 100000:
        raise ValueError("Batch size must be an integer in [1, 100000]")
    report, sides, attacks, opportunities = _inputs(source_path, model_path)
    if report["seed"] != 42:
        raise ValueError("Unexpected historical source")
    from ..official_scoring import RULE_VERSION
    delivery = load_model(model_path)
    if delivery.match_format != "T20" or delivery.artifact["archive_sha256"] != report["model"]["archive_sha256"]:
        raise ValueError("Model provenance does not match the frozen fixture")
    root = Path(output)
    if (root / "manifest.json").exists():
        raise FileExistsError("Completed run is immutable")
    root.mkdir(parents=True, exist_ok=True)
    lock_path = root / ".execute.lock"
    lock_path.touch(exist_ok=True)
    with lock_path.open("r") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if (root / "manifest.json").exists():
            raise FileExistsError("Completed run is immutable")
        sources = {"fixture": Path(source_path), "model": Path(model_path)}
        config = {"schema_version": 1, "status": "RUNNING", "run_type": "HISTORICAL_RESEARCH_ONLY",
                  "match_id": report["match_id"], "seed": seed, "total": total,
                  "batch_size": batch_size, "coverage": "PARTIAL_SCORECARD_NO_FIELDING_OR_DISMISSAL_TYPES",
                  "xi_evidence": report["xi_evidence"], "model_archive_sha256": report["model"]["archive_sha256"],
                  "code_revision": code_revision, "scoring_version": RULE_VERSION,
                  "input_sha256": {key: _sha256(path) for key, path in sources.items()}}
        config_path = root / "configuration.json"
        if config_path.exists():
            if _locked_read(config_path) != config:
                raise ValueError("Checkpoint configuration mismatch")
        else:
            _new_json(config_path, config)
        configuration_sha256 = _sha256(config_path)
        model = PopulationColdStart(delivery, gender=report["gender"],
                                   resolved_ids={p["id"] for side in sides for p in side})
    model.require_coverage([p["id"] for side in sides for p in side],
                           [p["id"] for attack in attacks for p in attack])
    batches = []
    expected_ids = [p["id"] for side in sides for p in side]
    children = np.random.SeedSequence(seed).spawn((total + batch_size - 1) // batch_size)
    for index, start in enumerate(range(0, total, batch_size)):
        count = min(batch_size, total - start)
        path = root / f"batch-{index:04d}.json"
        score_path = root / f"joint-scores-{index:04d}.npy"
        if path.exists():
            record = _locked_read(path)
            expected = {"batch": index, "seed": int(children[index].generate_state(1)[0]),
                        "start": start, "count": count, "configuration_sha256": configuration_sha256,
                        "status": "RESEARCH_UNCALIBRATED", "player_ids": expected_ids,
                        "coverage": "PARTIAL_SCORECARD_NO_FIELDING_OR_DISMISSAL_TYPES"}
            if any(record.get(key) != value for key, value in expected.items()):
                raise ValueError("Checkpoint mismatch")
            with score_path.open("rb") as stream:
                fcntl.flock(stream, fcntl.LOCK_SH)
                scores = np.load(stream)
            if scores.shape != (count, 22) or not np.isfinite(scores).all():
                raise ValueError("Invalid joint-score checkpoint")
            if _sha256(score_path) != record["joint_scores_sha256"]:
                raise ValueError("Joint-score checkpoint digest mismatch")
        else:
            batch_seed = int(children[index].generate_state(1)[0])
            began = time.perf_counter()
            result = BallByBallGenerativeSimulator(seed=batch_seed, delivery_model=model,
                                                   match_format="T20").simulate_match_samples(
                *sides, n_sims=count, bowling_attack_a=attacks[0], bowling_attack_b=attacks[1],
                opportunities=opportunities)
            scores = result["samples"]
            record = {"batch": index, "start": start, "count": count, "seed": batch_seed,
                      "status": "RESEARCH_UNCALIBRATED", "player_ids": result["player_ids"],
                      "legal_deliveries": sum(t["legal_balls"] for pair in result["traces"] for t in pair),
                      "coverage": result["coverage"], "elapsed_seconds": time.perf_counter() - began,
                      "configuration_sha256": configuration_sha256}
            if result["player_ids"] != expected_ids:
                raise ValueError("Simulator player order mismatch")
            _publish(score_path, lambda stream: np.save(stream, scores, allow_pickle=False))
            record["joint_scores_sha256"] = _sha256(score_path)
            record["peak_rss_kib"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
            del result, scores
            _new_json(path, record)
        batches.append(record)
    convergence = []
    for threshold in dict.fromkeys(n for n in (50000, 100000, total) if n <= total):
        remaining = threshold
        count = 0
        mean = np.zeros(22)
        m2 = np.zeros(22)
        for batch in batches:
            values = np.load(root / f"joint-scores-{batch['batch']:04d}.npy")[:remaining]
            if not len(values):
                break
            batch_mean = values.mean(axis=0)
            delta = batch_mean - mean
            count += len(values)
            mean += delta * len(values) / count
            m2 += values.var(axis=0) * len(values) + delta**2 * (count - len(values)) * len(values) / count
            remaining -= len(values)
        convergence.append({"completed_trajectories": threshold, "mean_points": mean.tolist(),
                            "mean_points_mcse": None if threshold < 2 else (np.sqrt(m2 / (threshold - 1)) / np.sqrt(threshold)).tolist()})
    manifest = {**config, "status": "RESEARCH_COMPLETE_NOT_CERTIFIED", "completed_trajectories": total,
                "legal_deliveries": sum(batch["legal_deliveries"] for batch in batches),
                "batches": batches, "population_fallback": model.metadata(),
                "convergence": convergence, "simulation_elapsed_seconds": sum(b["elapsed_seconds"] for b in batches),
                "current_invocation_elapsed_seconds": time.perf_counter() - started,
                "current_process_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "confirmed_participants": False, "designated_roles_verified": False,
                "predictive_certification": False, "production_eligible": False,
                "limitations": ["Historical previous-XI record, not independently confirmed XI/toss",
                                "Research-only population fallback for untrained players",
                                "Nine-event partial scorecard excludes fielding and dismissal types",
                                "Partial dated Dream11 scorer; no contest-field or rank certification",
                                "No claim of predictive improvement over the incumbent baseline"]}
    _new_json(root / "evaluation.json", {"player_ids": expected_ids, "convergence": convergence,
                                        "mean_points": convergence[-1]["mean_points"]})
    _new_json(root / "manifest.json", manifest)
    return manifest
