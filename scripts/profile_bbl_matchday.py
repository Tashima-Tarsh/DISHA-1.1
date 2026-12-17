"""Profile the existing BBL matchday runner on AWS without changing its semantics."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import subprocess
import sys
import time


def run_profile(*, python, script, prior, context, request, output, counts, batch_size):
    if not counts or any(type(count) is not int or count <= 0 for count in counts):
        raise ValueError("Positive trajectory counts required")
    results = []
    for count in counts:
        request_path = Path(request)
        request_data = json.loads(request_path.read_bytes())
        request_data["simulations"] = count
        profile_request = Path(output) / f"request-{count}.json"
        profile_request.parent.mkdir(parents=True, exist_ok=True)
        profile_request.write_text(json.dumps(request_data))
        destination = Path(output) / f"run-{count}"
        start = time.perf_counter()
        before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        completed = subprocess.run([python, script, "--prior", prior, "--context", context,
                                    "--request", str(profile_request), "--output", str(destination),
                                    "--batch-size", str(batch_size)], capture_output=True, text=True)
        elapsed = time.perf_counter() - start
        if completed.returncode:
            raise RuntimeError(completed.stderr[-3000:])
        report_path = destination / "report.json"
        report = json.loads(report_path.read_bytes())
        if report["simulation"]["count"] != count or report["simulation"]["audited_innings"] != 2 * count:
            raise RuntimeError("Profiled trajectory or ledger count mismatch")
        results.append({"trajectories": count, "audited_innings": 2 * count,
                        "elapsed_seconds": elapsed, "trajectories_per_second": count / elapsed,
                        "peak_rss_mb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024,
                        "report_sha256": hashlib.sha256(report_path.read_bytes()).hexdigest(),
                        "joint_sample_sha256": report["joint_sample_sha256"],
                        "command": completed.args})
    return {"status": "MEASURED_PROFILE_NOT_MODEL_VALIDATION", "results": results}


def main():
    parser = argparse.ArgumentParser()
    for key in ("python", "script", "prior", "context", "request", "output"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--counts", type=int, nargs="+", required=True)
    parser.add_argument("--batch-size", type=int, default=512)
    args = parser.parse_args()
    result = run_profile(python=args.python, script=args.script, prior=args.prior, context=args.context,
                         request=args.request, output=args.output, counts=args.counts, batch_size=args.batch_size)
    print(json.dumps(result, indent=2))
    Path(args.output, "profile.json").write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
