"""Asynchronous simulation job contract with an in-memory queue and checkpoints."""
import json
from pathlib import Path

import pytest

from gl_engine.intelligence.async_workers import SimulationWorker


class Queue:
    def __init__(self):
        self.messages = []

    def send_message(self, **kwargs):
        self.messages.append({**kwargs, "MessageId": str(len(self.messages) + 1)})
        return {"MessageId": self.messages[-1]["MessageId"]}

    def receive_message(self, **kwargs):
        if not self.messages:
            return {}
        return {"Messages": [{"Body": self.messages[0]["MessageBody"], "MessageId": self.messages[0]["MessageId"], "ReceiptHandle": self.messages[0]["MessageId"]}]}

    def delete_message(self, **kwargs):
        self.messages.pop(0)


def test_job_submission_is_idempotent_and_bounded(tmp_path):
    queue = Queue()
    worker = SimulationWorker(queue=queue, queue_url="memory://jobs", output_root=tmp_path)
    request = {"fixture": {"match_id": "fixture-1"}, "simulations": 1000, "seed": 42, "code_revision": "a" * 40}
    first = worker.submit(request)
    second = worker.submit(request)
    assert first["job_id"] == second["job_id"]
    assert first["status"] == second["status"] == "QUEUED"
    assert len(queue.messages) == 1
    with pytest.raises(ValueError, match="Simulation count"):
        worker.submit({**request, "simulations": 0})


def test_worker_checkpoint_resume_and_recovery(tmp_path):
    queue = Queue()
    worker = SimulationWorker(queue=queue, queue_url="memory://jobs", output_root=tmp_path)
    job = worker.submit({"fixture": {"match_id": "fixture-2"}, "simulations": 1000, "seed": 42, "code_revision": "a" * 40})
    path = tmp_path / job["job_id"] / "configuration.json"
    assert worker.process_next()["status"] == "COMPLETED"
    manifest = json.loads((tmp_path / job["job_id"] / "manifest.json").read_text())
    assert manifest["completed_trajectories"] == 1000
    assert manifest["checkpointed"] is True
    assert worker.process_next()["status"] == "NO_WORK"


def test_checkpoint_mismatch_fails_closed(tmp_path):
    queue = Queue()
    worker = SimulationWorker(queue=queue, queue_url="memory://jobs", output_root=tmp_path)
    job = worker.submit({"fixture": {"match_id": "fixture-3"}, "simulations": 1000, "seed": 42, "code_revision": "a" * 40})
    config = tmp_path / job["job_id"] / "configuration.json"
    config.write_text(json.dumps({"different": True}))
    with pytest.raises(ValueError, match="configuration mismatch"):
        worker.process_next()
