import json
from pathlib import Path

import pytest

from gl_engine.intelligence.worker_api import job_status, process_sqs_event, submit_job


class Queue:
    def __init__(self):
        self.messages = []

    def send_message(self, **kwargs):
        self.messages.append({**kwargs, "MessageId": str(len(self.messages) + 1)})
        return {"MessageId": self.messages[-1]["MessageId"]}

    def receive_message(self, **kwargs):
        if not self.messages:
            return {}
        return {"Messages": [{"Body": self.messages[0]["MessageBody"], "ReceiptHandle": self.messages[0]["MessageId"]}]}

    def delete_message(self, **kwargs):
        self.messages.pop(0)


def test_submission_status_and_sqs_recovery(tmp_path):
    queue = Queue()
    job = submit_job(None, queue=queue, queue_url="memory://jobs", output_root=str(tmp_path),
                     request={"fixture": {"match_id": "fixture"}, "simulations": 1000, "seed": 42, "code_revision": "a" * 40})
    assert job_status(job_id=job["job_id"], output_root=str(tmp_path))["status"] == "QUEUED"
    event = {"Records": [{"body": queue.messages[0]["MessageBody"], "receiptHandle": queue.messages[0]["MessageId"]}]}
    result = process_sqs_event(None, event, queue=queue, queue_url="memory://jobs", output_root=str(tmp_path))
    assert result["status"] == "COMPLETED"
    assert result["completed_trajectories"] == 1000
    assert job_status(job_id=job["job_id"], output_root=str(tmp_path))["status"] == "COMPLETED"
    assert not queue.messages


def test_lambda_job_route_submits_without_running_simulation(monkeypatch, tmp_path):
    import importlib.util
    class Queue:
        def send_message(self, **kwargs):
            return {"MessageId": "one"}
    monkeypatch.setenv("DATA_BUCKET", "test")
    monkeypatch.setenv("ARCHIVE_SHA", "a" * 64)
    monkeypatch.setenv("SIMULATION_QUEUE_URL", "memory://jobs")
    monkeypatch.setattr("boto3.client", lambda service: Queue())
    spec = importlib.util.spec_from_file_location("worker_route_test", Path(__file__).parents[1] / "infra/aws/research_runtime_handler.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    event = {"httpMethod": "POST", "pathParameters": {"proxy": "simulation/jobs"},
             "requestContext": {"authorizer": {"claims": {"sub": "00000000-0000-0000-0000-000000000001"}}},
             "body": json.dumps({"fixture": {"match_id": "fixture"}, "simulations": 1000, "seed": 42, "code_revision": "a" * 40})}
    result = module.handler(event, None)
    assert result["statusCode"] == 202
    assert len(json.loads(result["body"])["job_id"]) == 32


def test_worker_rejects_malformed_sqs_event(tmp_path):
    with pytest.raises(ValueError, match="Exactly one"):
        process_sqs_event(None, {"Records": []}, queue=Queue(), queue_url="memory://jobs", output_root=str(tmp_path))
