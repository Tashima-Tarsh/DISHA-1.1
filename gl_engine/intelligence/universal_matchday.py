"""Format-aware, ledger-audited cricket research batch runner (T20 and ODI)."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import os
import tempfile
import numpy as np

from .pipeline import Fixture, analyze_fixture


def _atomic_json(path, value):
    """Publish an owner-only checkpoint after its complete content reaches disk."""
    payload = json.dumps(value, allow_nan=False, sort_keys=True).encode("utf-8")
    descriptor, name = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(payload)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    except BaseException:
        try:
            os.unlink(name)
        except FileNotFoundError:
            pass
        raise


def _artifact_identity(directory, fixture):
    """Bind checkpoint reuse to input bytes and executable research code."""
    from .. import ball_simulator
    from . import delivery, evidence, pipeline

    match_format = "T20" if fixture.format == "IT20" else fixture.format
    suffix = "" if match_format == "T20" else "-" + match_format
    stem = f"{fixture.gender}{suffix}"
    paths = [Path(directory) / f"{stem}.json", Path(directory) / f"{stem}-evidence.json"]
    paths += [Path(module.__file__).resolve() for module in
              (ball_simulator, delivery, evidence, pipeline)]
    paths.append(Path(__file__).resolve())
    digests = {}
    for path in paths:
        if not path.is_file():
            raise ValueError(f"Required checkpoint artifact missing: {path.name}")
        digests[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
    return digests



def batch_sizes(n_sims, batch_size):
    sizes = []
    remaining = n_sims
    while remaining:
        take = min(batch_size, remaining)
        if remaining - take == 1:
            take -= 1
        sizes.append(take)
        remaining -= take
    if sizes[0] == 1:
        # analyze_fixture requires at least two trajectories in every batch.
        sizes = [sizes[0] + sizes[1], *sizes[2:]]
    return sizes


def run_batches(fixture, *, directory, n_sims, seed, batch_size=128,
                 allow_population_prior=False, analyze=analyze_fixture,
                 phase_artifact=None, competition=None, competition_context_path=None, competition_context_sha256=None, contest=None,
                 checkpoint_directory=None, resume=False, before_batch=None, checkpoint_writer=None, after_batch=None):
    """Return a common scenario matrix and provenance. Never infer a certified forecast."""
    if fixture.format not in ("T20", "ODI"):
        raise ValueError("Use T20 for league/international T20, ODI for 50-over matches")
    if type(n_sims) is not int or not 2 <= n_sims <= 300000:
        raise ValueError("Require 2-300000 trajectories")
    if type(batch_size) is not int or not 2 <= batch_size <= 1000:
        raise ValueError("Require batch size 2-1000")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Require unsigned 32-bit seed")
    for callback in (before_batch, checkpoint_writer, after_batch):
        if callback is not None and not callable(callback):
            raise ValueError("Batch callbacks must be callable")
    if not all(p.role is not None for p in fixture.team_a + fixture.team_b):
        raise ValueError("Explicit sourced player roles required")
    sizes = batch_sizes(n_sims, batch_size)
    seeds = [int(s.generate_state(1)[0]) for s in np.random.SeedSequence(seed).spawn(len(sizes))]
    if len(set(seeds)) != len(seeds):
        raise RuntimeError("Batch seed collision")
    samples, totals, wickets, wins = [], {"A": [], "B": []}, {"A": [], "B": []}, Counter()
    scenario_summaries = []
    identity = None
    first = None
    roster = None
    if contest is not None and n_sims<24:
        raise ValueError("Joint contest analysis requires at least 24 trajectories")
    checkpoint = None
    if checkpoint_directory is not None:
        checkpoint = Path(checkpoint_directory)
        checkpoint.mkdir(parents=True, exist_ok=True, mode=0o700)
        os.chmod(checkpoint, 0o700)
        if (checkpoint / "report.json").exists() or (checkpoint / "joint_samples.npy").exists():
            raise ValueError("Checkpoint directory must not contain a completed bundle")
        request = {"fixture": fixture.model_dump(mode="json"), "n_sims": n_sims,
                   "seed": seed, "batch_size": batch_size, "batch_sizes": sizes,
                   "allow_population_prior": allow_population_prior, "competition": competition,
                   "phase_artifact_sha256": None if phase_artifact is None else hashlib.sha256(Path(phase_artifact).read_bytes()).hexdigest(),
                   "competition_context_sha256": competition_context_sha256,
                   "artifact_identity": _artifact_identity(directory, fixture),
                   "contest": contest}
        request_bytes = json.dumps(request, allow_nan=False, sort_keys=True).encode("utf-8")
        request_sha256 = hashlib.sha256(request_bytes).hexdigest()
        checkpoint_path = checkpoint / "request.json"
        if checkpoint_path.exists():
            if not resume or checkpoint_path.read_bytes() != request_bytes:
                raise ValueError("Checkpoint request differs; use a new directory")
        else:
            _atomic_json(checkpoint_path, request)
    for batch_index, (count, batch_seed) in enumerate(zip(sizes, seeds)):
        if before_batch is not None:
            before_batch(batch_index)
        saved = None
        if checkpoint is not None:
            saved_path = checkpoint / f"batch-{batch_index}.json"
            if saved_path.exists():
                if not resume:
                    raise ValueError("Existing batch requires resume=true")
                saved = json.loads(saved_path.read_bytes())
                if saved.get("count") != count or saved.get("seed") != batch_seed or saved.get("index") != batch_index or saved.get("request_sha256") != request_sha256:
                    raise ValueError("Checkpoint batch identity mismatch")
                r = saved["result"]
                result_sha256 = hashlib.sha256(json.dumps(r, allow_nan=False, sort_keys=True).encode("utf-8")).hexdigest()
                if result_sha256 != saved.get("sha256"):
                    raise ValueError("Checkpoint batch checksum mismatch")
        if saved is None:
            phase_kwargs = {} if phase_artifact is None else {"phase_artifact": phase_artifact, "competition": competition}
            if competition_context_path is not None:
                phase_kwargs.update(competition=competition, competition_context_path=competition_context_path,
                                    competition_context_sha256=competition_context_sha256)
            r = analyze(fixture, directory=directory, n_sims=count, seed=batch_seed,
                        allow_population_prior=allow_population_prior, include_samples=True,
                        audit_ledgers=True, persist=False, **phase_kwargs)
        ids = r["player_ids"]
        x = np.asarray(r["joint_samples"], dtype=np.float64)
        if len(ids) != 22 or len(set(ids)) != 22 or x.shape != (count, 22) or not np.isfinite(x).all():
            raise RuntimeError("Invalid joint sample matrix")
        if r["audited_innings"] != 2*count:
            raise RuntimeError("Incomplete ledger audit")
        if contest is not None:
            current = [{k:p[k] for k in ("id","name","side","role")} for p in r.get("players",[])]
            if len(current)!=22 or set(p["id"] for p in current)!=set(ids):
                raise RuntimeError("Missing sourced matchday roster")
            if roster is None: roster=current
            elif roster!=current: raise RuntimeError("Batch roster drift")
        scenario = r.get("scenario_intelligence")
        if (not isinstance(scenario, dict) or scenario.get("sample_count") != count
                or scenario.get("calibrated") is not False or len(scenario.get("scenarios", [])) != 50):
            raise RuntimeError("Complete uncalibrated scenario batch summary required")
        scenario_summaries.append(scenario)
        binding = (ids, r["model"], r["historical_evidence"], r["rule_version"], r.get("phase_adjustment"), r.get("competition_context"))
        if identity is None:
            identity = binding
            first = {k:r[k] for k in ("model", "historical_evidence", "rule_version", "coverage", "opportunity_estimates")}
            if phase_artifact is not None:
                if not r.get("phase_adjustment"):
                    raise RuntimeError("Requested phase correction missing from batch provenance")
                first["phase_adjustment"] = r["phase_adjustment"]
            if competition_context_path is not None:
                if not r.get("competition_context"):
                    raise RuntimeError("Requested competition context missing from batch provenance")
                first["competition_context"] = r["competition_context"]
        elif binding != identity:
            raise RuntimeError("Batch model or player identity drift")
        for side in ("A", "B"):
            if len(r["team_totals"][side]) != count or len(r["wickets"][side]) != count:
                raise RuntimeError("Incomplete score arrays")
            totals[side].extend(r["team_totals"][side])
            wickets[side].extend(r["wickets"][side])
        wins.update("A" if a > b else "B" if b > a else "TIE" for a,b in
                    zip(r["team_totals"]["A"], r["team_totals"]["B"]))
        samples.append(x)
        if checkpoint is not None and saved is None:
            saved_result = {"index": batch_index, "count": count, "seed": batch_seed, "request_sha256": request_sha256,
                            "sha256": hashlib.sha256(json.dumps(r, allow_nan=False, sort_keys=True).encode("utf-8")).hexdigest(), "result": r}
            _atomic_json(checkpoint / f"batch-{batch_index}.json", saved_result)
            if checkpoint_writer is not None:
                checkpoint_writer(batch_index, saved_result, request_bytes)
        if after_batch is not None:
            after_batch(batch_index, sum(len(batch) for batch in samples))
    x = np.concatenate(samples)
    if len(x) != n_sims:
        raise RuntimeError("Incomplete trajectory count")
    ids = identity[0]
    report = {
        "status": "FORMAT_AWARE_RESEARCH_NOT_CERTIFIED",
        "fixture": fixture.model_dump(mode="json"),
        "format": fixture.format, "competition": competition, "research_only": True,
        "player_ids": ids, "n_sims": n_sims, "seed": seed, "batch_seeds": seeds,
        "batch_sizes": sizes, "audited_innings": 2*n_sims,
        "checkpoint": None if checkpoint is None else {"request_sha256": request_sha256, "completed_batches": len(sizes)},
        "win_counts": dict(wins),
        "team_run_quantiles": {k: np.quantile(v,[.1,.5,.9]).tolist() for k,v in totals.items()},
        "team_wicket_quantiles": {k: np.quantile(v,[.1,.5,.9]).tolist() for k,v in wickets.items()},
        "player_mean": x.mean(axis=0).tolist(),
        "player_mcse": (x.std(axis=0,ddof=1)/np.sqrt(n_sims)).tolist(),
        "player_quantiles": np.quantile(x,[.1,.5,.9,.95,.99],axis=0).tolist(),
        "covariance": np.cov(x,rowvar=False).tolist(),
        "provenance": first,
        "limitations": ["Caller-attested fixture and roles", "Partial scorecard model",
                        "No competition-specific surge or replacement rules in generic path",
                        "No independent fantasy or contest-rank calibration"],
        "predictive_validation": False,
    }
    from .scenario_reporting import combine_match_summaries
    report["scenario_intelligence"] = combine_match_summaries(scenario_summaries)
    if contest is not None:
        from .bbl_gl_joint import optimize_matchday
        report["players"]=roster
        report["match_id"]=report["fixture"].get("match_id")
        report["gl"]=optimize_matchday(report,x,contest)
    return report, x

def write_bundle(output, report, samples):
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    path = output/"joint_samples.npy"
    descriptor, temporary = tempfile.mkstemp(dir=output, prefix="joint_samples.npy.", suffix=".tmp")
    try:
        with os.fdopen(descriptor, "wb") as stream:
            np.save(stream, samples, allow_pickle=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except FileNotFoundError:
            pass
        raise
    report = {**report, "sample_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    target = output/"report.json"
    _atomic_json(target, report)
    return report
