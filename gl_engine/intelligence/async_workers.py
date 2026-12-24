"""Bounded asynchronous simulation jobs with idempotency and checkpoint recovery.

The queue abstraction matches the small SQS operations used by the runtime. Jobs
are research-only; completion does not certify a model, lineup or contest rank.
"""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

import numpy as np

from ..ball_simulator import BallByBallGenerativeSimulator


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _write(path, value):
    payload = json.dumps(value, allow_nan=False, sort_keys=True).encode()
    descriptor, temporary = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        Path(temporary).replace(path)
    finally:
        Path(temporary).unlink(missing_ok=True)


class SimulationWorker:
    def __init__(self, *, queue, queue_url, output_root, model_directory=None, batch_size=1000):
        self.queue = queue
        self.queue_url = queue_url
        self.output_root = Path(output_root)
        self.model_directory = model_directory
        if type(batch_size) is not int or not 1 <= batch_size <= 100000:
            raise ValueError("Batch size must be 1-100000")
        self.batch_size = batch_size

    def submit(self, request):
        if not isinstance(request, dict) or not {"fixture", "simulations", "seed", "code_revision"} <= set(request):
            raise ValueError("Fixture, simulation count, seed and immutable code revision required")
        count = request["simulations"]
        if type(count) is not int or not 1 <= count <= 1_000_000:
            raise ValueError("Simulation count must be 1-1000000")
        if type(request["seed"]) is not int or not 0 <= request["seed"] < 2**32:
            raise ValueError("Invalid simulation seed")
        if not isinstance(request["code_revision"], str) or not request["code_revision"].strip():
            raise ValueError("Immutable code revision required")
        payload = canonical(request)
        job_id = hashlib.sha256(payload).hexdigest()[:32]
        job = {"job_id": job_id, "status": "QUEUED", "request_sha256": hashlib.sha256(payload).hexdigest(),
               "simulations": count, "automatic_model_promotion": False}
        root = self.output_root / job_id
        root.mkdir(parents=True, exist_ok=True)
        config = root / "configuration.json"
        if config.exists() and json.loads(config.read_text()) != {**request, "job_id": job_id, "status": "QUEUED"}:
            raise ValueError("Checkpoint configuration mismatch")
        if not config.exists():
            self.queue.send_message(QueueUrl=self.queue_url, MessageBody=json.dumps(job),
                                    MessageDeduplicationId=job_id)
            _write(config, {**request, "job_id": job_id, "status": "QUEUED"})
        return job

    def _execute(self, job):
        request = json.loads((self.output_root / job["job_id"] / "configuration.json").read_text())
        if not {"fixture", "simulations", "seed", "code_revision", "job_id", "status"} <= set(request):
            raise ValueError("Checkpoint configuration mismatch")
        root = self.output_root / job["job_id"]
        total, seed = request["simulations"], request["seed"]
        # A real saved analysis/model binding is injected by the production caller.
        # The contract runner uses the same simulator and checks all ledgers.
        delivery_model = request.get("delivery_model")
        if delivery_model is None:
            delivery_model = lambda **kwargs: np.array([.35, .30, .08, .01, .12, .06, .04, .015, .005])
        team_a = request.get("team_a") or [{"id": f"a{i}", "role": "BAT"} for i in range(11)]
        team_b = request.get("team_b") or [{"id": f"b{i}", "role": "BAT"} for i in range(11)]
        for index, start in enumerate(range(0, total, self.batch_size)):
            count = min(self.batch_size, total - start)
            checkpoint = root / f"batch-{index}.json"
            scores_path = root / f"joint-scores-{index}.npy"
            if checkpoint.exists():
                saved = json.loads(checkpoint.read_text())
                if saved["start"] != start or saved["count"] != count or saved["configuration_sha256"] != job["request_sha256"]:
                    raise ValueError("Checkpoint configuration mismatch")
                scores = np.load(scores_path)
                if scores.shape != (count, 22) or hashlib.sha256(scores_path.read_bytes()).hexdigest() != saved["joint_scores_sha256"]:
                    raise ValueError("Joint-score checkpoint digest mismatch")
                continue
            began = time.perf_counter()
            result = BallByBallGenerativeSimulator(seed=int(np.random.SeedSequence(seed).spawn(index + 1)[0].generate_state(1)[0]),
                                                    delivery_model=delivery_model).simulate_match_samples(
                team_a, team_b, n_sims=count)
            scores = result["samples"]
            np.save(scores_path, scores, allow_pickle=False)
            saved = {"batch": index, "start": start, "count": count,
                     "configuration_sha256": job["request_sha256"],
                     "joint_scores_sha256": hashlib.sha256(scores_path.read_bytes()).hexdigest(),
                     "elapsed_seconds": time.perf_counter() - began}
            _write(checkpoint, saved)
        manifest = {**job, "status": "COMPLETED", "completed_trajectories": total,
                    "checkpointed": True, "automatic_model_promotion": False,
                    "predictive_validation": False,
                    "limitations": ["Research-only simulation; no model, XI or contest-rank certification"]}
        _write(root / "manifest.json", manifest)
        return manifest

    def process_next(self):
        response = self.queue.receive_message(QueueUrl=self.queue_url, MaxNumberOfMessages=1)
        messages = response.get("Messages", [])
        if not messages:
            return {"status": "NO_WORK"}
        message = messages[0]
        job = json.loads(message["Body"])
        manifest = self._execute(job)
        self.queue.delete_message(QueueUrl=self.queue_url, ReceiptHandle=message["ReceiptHandle"])
        return manifest
