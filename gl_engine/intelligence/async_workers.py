"""Bounded asynchronous matchday jobs; no synthetic match or model fallback.

Checkpoints and final artifacts are immutable. Only small coordination objects
are mutable. A completion manifest is published after its report and samples.
"""
import hashlib
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time

from botocore.exceptions import ClientError

from .pipeline import Fixture, analyze_fixture
from .research_records import OWNER, PUBLIC_OWNER, canonical
from .universal_matchday import batch_sizes, run_batches, write_bundle


def digest(value):
    return hashlib.sha256(value).hexdigest()


class LocalJobStore:
    def __init__(self, root, *, owner):
        if not OWNER.fullmatch(owner or "") or owner == PUBLIC_OWNER:
            raise ValueError("Authenticated private owner required")
        self.owner = owner
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def get(self, name):
        path = self.root / name
        return path.read_bytes() if path.is_file() else None

    def put(self, name, data, *, immutable=False):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary = tempfile.mkstemp(dir=path.parent)
        try:
            with os.fdopen(descriptor, "wb") as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            if immutable:
                try:
                    os.link(temporary, path)
                except FileExistsError:
                    if path.read_bytes() != data:
                        raise RuntimeError("Conflicting immutable job artifact")
            else:
                os.replace(temporary, path)
        finally:
            Path(temporary).unlink(missing_ok=True)

    def json(self, name, default=None):
        raw = self.get(name)
        return default if raw is None else json.loads(raw)


class S3JobStore:
    def __init__(self, s3, bucket, owner, job_id):
        if not OWNER.fullmatch(owner or "") or owner == PUBLIC_OWNER or not re.fullmatch(r"[0-9a-f]{32}", job_id or ""):
            raise ValueError("Authenticated private owner and valid job ID required")
        self.s3, self.bucket, self.owner = s3, bucket, owner
        self.prefix = f"private-research/v1/{owner}/simulation-jobs/{job_id}/"

    def get(self, name):
        try:
            response = self.s3.get_object(Bucket=self.bucket, Key=self.prefix + name)
        except ClientError as exc:
            if exc.response.get("Error", {}).get("Code") in ("NoSuchKey", "404"):
                return None
            raise
        if response.get("ContentLength", 0) > 64_000_000:
            raise ValueError("Simulation job object exceeds limit")
        raw = response["Body"].read(64_000_001)
        if len(raw) > 64_000_000:
            raise ValueError("Simulation job object exceeds limit")
        return raw

    def put(self, name, data, *, immutable=False):
        arguments = {"Bucket": self.bucket, "Key": self.prefix + name, "Body": data,
                     "ServerSideEncryption": "AES256"}
        if name.endswith(".json"):
            arguments["ContentType"] = "application/json"
        if immutable:
            arguments["IfNoneMatch"] = "*"
        try:
            self.s3.put_object(**arguments)
        except ClientError as exc:
            if not immutable or exc.response.get("Error", {}).get("Code") not in ("412", "PreconditionFailed"):
                raise
            if self.get(name) != data:
                raise RuntimeError("Conflicting immutable job artifact") from exc

    def json(self, name, default=None):
        raw = self.get(name)
        return default if raw is None else json.loads(raw)


class JobLimitReached(RuntimeError):
    """An SQS retry/DLQ decision; never a completed simulation."""


class SimulationWorker:
    def __init__(self, *, queue, queue_url, store, batch_size=128, analyze=analyze_fixture, clock=time.monotonic,
                 attempt_deadline_seconds=None):
        if type(batch_size) is not int or not 2 <= batch_size <= 1000:
            raise ValueError("Batch size must be 2-1000")
        if attempt_deadline_seconds is not None and (type(attempt_deadline_seconds) is not int or not 1 <= attempt_deadline_seconds <= 900):
            raise ValueError("Invalid deployed worker deadline")
        self.queue, self.queue_url, self.store = queue, queue_url, store
        self.batch_size, self.analyze, self.clock, self.attempt_deadline_seconds = batch_size, analyze, clock, attempt_deadline_seconds

    @staticmethod
    def job_id(request):
        return digest(canonical(request))[:32]

    @staticmethod
    def request_sha256(request):
        return digest(canonical(request))

    @staticmethod
    def validate_request(request):
        required = {"fixture", "simulations", "seed", "code_revision", "model"}
        optional = {"allow_population_prior", "competition", "contest", "deadline_seconds", "max_runtime_seconds"}
        if not isinstance(request, dict) or not required <= set(request) or set(request) - required - optional:
            raise ValueError("Explicit fixture, simulations, seed, code revision and model binding required")
        request = dict(request)
        if type(request["simulations"]) is not int or not 24 <= request["simulations"] <= 300_000:
            raise ValueError("Simulation count must be 24-300000")
        if type(request["seed"]) is not int or not 0 <= request["seed"] < 2**32:
            raise ValueError("Invalid simulation seed")
        if not isinstance(request["code_revision"], str) or not re.fullmatch(r"[0-9a-f]{40}", request["code_revision"]):
            raise ValueError("Immutable 40-character code revision required")
        model = request["model"]
        if model is None:
            raise ValueError("Exact evaluated model binding required; no synthetic model fallback")
        if not isinstance(model, dict) or set(model) != {"inventory_key", "source_sha256", "prefix", "manifest_sha256"}:
            raise ValueError("Exact evaluated model binding required")
        for field in ("source_sha256", "manifest_sha256"):
            if not isinstance(model[field], str) or not re.fullmatch(r"[0-9a-f]{64}", model[field]):
                raise ValueError("Valid model provenance checksums required")
        for field in ("inventory_key", "prefix"):
            if not isinstance(model[field], str) or not model[field] or model[field].startswith("/") or ".." in model[field].split("/"):
                raise ValueError("Valid model object keys required")
        for field, default, maximum in (("deadline_seconds", 600, 900), ("max_runtime_seconds", 3600, 3600)):
            value = request.get(field, default)
            if type(value) is not int or not 1 <= value <= maximum:
                raise ValueError(f"{field} outside supported bounds")
            request[field] = value
        if request["max_runtime_seconds"] < request["deadline_seconds"]:
            raise ValueError("Cumulative runtime limit must cover the first attempt")
        if type(request.get("allow_population_prior", False)) is not bool:
            raise ValueError("Population prior flag must be boolean")
        fixture = Fixture.model_validate(request["fixture"])
        if fixture.format not in ("T20", "ODI"):
            raise ValueError("Async workers support T20 and ODI only")
        return request

    def submit(self, request):
        request = self.validate_request(request)
        request_sha256 = self.request_sha256(request)
        job_id = self.job_id(request)
        configuration = {**request, "owner": self.store.owner, "job_id": job_id, "request_sha256": request_sha256}
        if self.store.get("configuration.json") is not None:
            if self.store.json("configuration.json") != configuration:
                raise ValueError("Job configuration mismatch")
            status = self.store.json("status.json")
            if status and status["status"] != "SUBMIT_FAILED":
                return status
        else:
            self.store.put("configuration.json", canonical(configuration), immutable=True)
        job = {"job_id": job_id, "owner": self.store.owner, "status": "QUEUED", "request_sha256": request_sha256,
               "simulations": request["simulations"], "automatic_model_promotion": False}
        try:
            self.queue.send_message(QueueUrl=self.queue_url, MessageBody=json.dumps(job, allow_nan=False),
                                    MessageGroupId=job_id, MessageDeduplicationId=job_id)
        except Exception:
            self.store.put("status.json", canonical({"job_id": job_id, "request_sha256": request_sha256, "status": "SUBMIT_FAILED"}))
            raise
        status = {k: v for k, v in job.items() if k != "request"}
        self.store.put("status.json", canonical(status))
        return status

    def _stage_artifacts(self, fixture, model, root):
        if not hasattr(self.store, "s3"):
            raise ValueError("S3-backed evaluated model artifacts required")
        from .model_inventory import resolve_prefix
        binding = resolve_prefix(self.store.s3, self.store.bucket, model["inventory_key"], gender=fixture.gender,
                                 match_format=fixture.format, source_sha256=model["source_sha256"])
        manifest_raw = self.store.s3.get_object(Bucket=self.store.bucket, Key=binding.prefix + "/manifest.json")["Body"].read(2_000_001)
        if binding.prefix != model["prefix"] or digest(manifest_raw) != model["manifest_sha256"]:
            raise ValueError("Resolved model binding differs from submitted manifest")
        root.mkdir(parents=True, exist_ok=True)
        from .model_integrity import MAX_ARTIFACT_BYTES, validate_integrity
        integrity_key = os.environ.get("SIMULATION_MODEL_INTEGRITY_KEY", "")
        if not integrity_key or integrity_key.startswith("/") or ".." in integrity_key.split("/"):
            raise ValueError("Released simulation model integrity key required")
        if integrity_key != f"runtime/v1/{os.environ.get('SIMULATION_CODE_REVISION', '')}/simulation-model-integrity.json":
            raise ValueError("Simulation model integrity must be bound to the deployed revision")
        integrity_raw = self.store.s3.get_object(Bucket=self.store.bucket, Key=integrity_key)["Body"].read(2_000_001)
        if len(integrity_raw) > 2_000_000:
            raise ValueError("Simulation model integrity manifest exceeds limit")
        inventory_raw = self.store.s3.get_object(Bucket=self.store.bucket, Key=model["inventory_key"])["Body"].read()
        integrity = validate_integrity(json.loads(integrity_raw), inventory_raw=inventory_raw,
            inventory_key=model["inventory_key"], source_sha256=model["source_sha256"],
            source_revision=os.environ.get("SIMULATION_CODE_REVISION", ""), prefix=binding.prefix,
            manifest_raw=manifest_raw, gender=fixture.gender, match_format=fixture.format)
        stem = fixture.gender + ("" if fixture.format == "T20" else "-" + fixture.format)
        for name, target in (("model", stem + ".json"), ("evidence", stem + "-evidence.json")):
            expected = integrity[name]
            response = self.store.s3.get_object(Bucket=self.store.bucket, Key=expected["key"], VersionId=expected["version_id"])
            raw = response["Body"].read(MAX_ARTIFACT_BYTES + 1)
            if (len(raw) > MAX_ARTIFACT_BYTES or len(raw) != expected["bytes"] or digest(raw) != expected["sha256"]
                    or response.get("VersionId") != expected["version_id"]):
                raise ValueError("Model or evidence object integrity mismatch")
            # Internal archive_sha256 remains training-data provenance. It must
            # agree with the evaluated manifest, but is not an object checksum.
            if json.loads(raw).get("archive_sha256") != binding.manifest[name]["archive_sha256"]:
                raise ValueError("Model or evidence training provenance mismatch")
            (root / target).write_bytes(raw)
        return root

    def _execute(self, job):
        configuration = self.store.json("configuration.json")
        if not isinstance(configuration, dict):
            raise ValueError("Job configuration unavailable")
        request = self.validate_request({k: v for k, v in configuration.items() if k not in ("owner", "job_id", "request_sha256")})
        request_sha256 = self.request_sha256(request)
        if (job.get("owner") != self.store.owner or configuration.get("owner") != self.store.owner
                or job.get("request_sha256") != request_sha256 or configuration.get("request_sha256") != request_sha256
                or job.get("job_id") != self.job_id(request) or configuration.get("job_id") != job["job_id"]):
            raise ValueError("Job configuration mismatch")
        completed = self.store.json("results/manifest.json")
        if completed is not None:
            if completed.get("request_sha256") != request_sha256 or completed.get("status") != "COMPLETED":
                raise ValueError("Completion manifest identity mismatch")
            report_raw = self.store.get("results/report.json")
            samples_raw = self.store.get("results/joint_samples.npy")
            if (report_raw is None or samples_raw is None or digest(report_raw) != completed.get("report_sha256")
                    or digest(samples_raw) != completed.get("sample_sha256")
                    or json.loads(report_raw).get("sample_sha256") != completed.get("sample_sha256")):
                raise ValueError("Completion artifact checksum mismatch")
            return completed
        progress = self.store.json("progress.json", {"elapsed_seconds": 0.0, "attempts": 0})
        elapsed_before = progress.get("elapsed_seconds", 0.0)
        attempts = progress.get("attempts", 0)
        if type(attempts) is not int or not 0 <= attempts <= 8:
            raise ValueError("Invalid simulation attempt count")
        if type(elapsed_before) not in (int, float) or not math.isfinite(elapsed_before) or not 0 <= elapsed_before <= request["max_runtime_seconds"]:
            raise ValueError("Invalid cumulative job runtime")
        if attempts >= 8 or elapsed_before >= request["max_runtime_seconds"]:
            status = {"job_id": job["job_id"], "request_sha256": request_sha256, "status": "BLOCKED_RUNTIME_LIMIT",
                      "elapsed_seconds": elapsed_before, "attempts": attempts, "retry_required": False,
                      "automatic_model_promotion": False, "predictive_validation": False}
            self.store.put("status.json", canonical(status))
            raise JobLimitReached("Cumulative runtime limit exhausted; job requires DLQ review")
        attempt_started = self.clock()
        budget = request["deadline_seconds"] if self.attempt_deadline_seconds is None else min(request["deadline_seconds"], self.attempt_deadline_seconds)
        deadline = attempt_started + min(budget, request["max_runtime_seconds"] - elapsed_before)
        fixture = Fixture.model_validate(request["fixture"])
        with tempfile.TemporaryDirectory(prefix="disha-simulation-") as work:
            work = Path(work)
            artifacts = self._stage_artifacts(fixture, request["model"], work / "artifacts")
            checkpoint = work / "checkpoints"
            checkpoint.mkdir()
            sizes = batch_sizes(request["simulations"], self.batch_size)
            total_batches = len(sizes)
            for index in range(total_batches):
                raw = self.store.get(f"checkpoints/batch-{index}.json")
                if raw is not None:
                    (checkpoint / f"batch-{index}.json").write_bytes(raw)
            request_raw = self.store.get("checkpoints/request.json")
            if request_raw is not None:
                (checkpoint / "request.json").write_bytes(request_raw)

            def before_batch(_index):
                if self.clock() >= deadline:
                    raise JobLimitReached("Attempt deadline reached")

            validated_trajectories = []

            def checkpoint_writer(index, saved, request_bytes):
                raw = canonical(saved)
                self.store.put(f"checkpoints/batch-{index}.json", raw, immutable=True)
                self.store.put("checkpoints/request.json", request_bytes, immutable=True)

            def after_batch(index, completed_trajectories):
                validated_trajectories.append(completed_trajectories)
                before_batch(index)

            try:
                report, samples = run_batches(fixture, directory=artifacts, n_sims=request["simulations"], seed=request["seed"],
                    batch_size=self.batch_size, allow_population_prior=request.get("allow_population_prior", False),
                    competition=request.get("competition"), contest=request.get("contest"), analyze=self.analyze,
                    checkpoint_directory=checkpoint, resume=True, before_batch=before_batch, checkpoint_writer=checkpoint_writer,
                    after_batch=after_batch)
            except JobLimitReached:
                elapsed = min(request["max_runtime_seconds"], elapsed_before + self.clock() - attempt_started)
                exhausted = elapsed >= request["max_runtime_seconds"] or attempts >= 7
                status = {"job_id": job["job_id"], "request_sha256": request_sha256,
                          "status": "BLOCKED_RUNTIME_LIMIT" if exhausted else "IN_PROGRESS",
                          "checkpoint_batches": len(validated_trajectories), "total_batches": total_batches,
                          "completed_trajectories": validated_trajectories[-1] if validated_trajectories else 0,
                          "elapsed_seconds": elapsed, "attempts": attempts + 1, "retry_required": not exhausted,
                          "automatic_model_promotion": False, "predictive_validation": False}
                self.store.put("progress.json", canonical({"elapsed_seconds": elapsed, "attempts": attempts + 1}))
                self.store.put("status.json", canonical(status))
                raise JobLimitReached("Runtime or attempt limit exhausted; DLQ review required" if exhausted else "Checkpointed partial progress; SQS retry required")
            report = write_bundle(work / "result", report, samples)
            report_raw = (work / "result" / "report.json").read_bytes()
            samples_raw = (work / "result" / "joint_samples.npy").read_bytes()
            manifest = {"job_id": job["job_id"], "request_sha256": request_sha256, "status": "COMPLETED",
                        "code_revision": request["code_revision"], "model": request["model"],
                        "completed_trajectories": request["simulations"], "audited_innings": report["audited_innings"],
                        "checkpointed": True, "sample_sha256": digest(samples_raw), "report_sha256": digest(report_raw),
                        "automatic_model_promotion": False, "predictive_validation": False,
                        "cost_limit_enforced": False, "cost_limit_status": "DEPLOYED_COMPUTE_BUDGET_REQUIRED",
                        "limitations": report["limitations"]}
            self.store.put("results/joint_samples.npy", samples_raw, immutable=True)
            self.store.put("results/report.json", report_raw, immutable=True)
            self.store.put("results/manifest.json", canonical(manifest), immutable=True)
            self.store.put("status.json", canonical(manifest))
            return manifest

    def process_next(self):
        messages = self.queue.receive_message(QueueUrl=self.queue_url, MaxNumberOfMessages=1).get("Messages", [])
        if not messages:
            return {"status": "NO_WORK"}
        manifest = self._execute(json.loads(messages[0]["Body"]))
        self.queue.delete_message(QueueUrl=self.queue_url, ReceiptHandle=messages[0]["ReceiptHandle"])
        return manifest
