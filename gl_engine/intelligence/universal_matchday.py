"""Format-aware, ledger-audited cricket research batch runner (T20 and ODI)."""
from collections import Counter
from pathlib import Path
import hashlib
import json
import numpy as np

from .pipeline import Fixture, analyze_fixture

def run_batches(fixture, *, directory, n_sims, seed, batch_size=128,
                allow_population_prior=False, analyze=analyze_fixture,
                phase_artifact=None, competition=None, competition_context_path=None, competition_context_sha256=None, contest=None):
    """Return a common scenario matrix and provenance. Never infer a certified forecast."""
    if fixture.format not in ("T20", "ODI"):
        raise ValueError("Use T20 for league/international T20, ODI for 50-over matches")
    if type(n_sims) is not int or not 2 <= n_sims <= 300000:
        raise ValueError("Require 2-300000 trajectories")
    if type(batch_size) is not int or not 2 <= batch_size <= 1000:
        raise ValueError("Require batch size 2-1000")
    if type(seed) is not int or not 0 <= seed < 2**32:
        raise ValueError("Require unsigned 32-bit seed")
    if not all(p.role is not None for p in fixture.team_a + fixture.team_b):
        raise ValueError("Explicit sourced player roles required")
    if batch_size == 2 and n_sims % 2:
        raise ValueError("Odd scenario count requires batch size at least 3")
    sizes = []
    remaining = n_sims
    while remaining:
        take = min(batch_size, remaining)
        if remaining - take == 1:
            take -= 1
        sizes.append(take)
        remaining -= take
    seeds = [int(s.generate_state(1)[0]) for s in np.random.SeedSequence(seed).spawn(len(sizes))]
    if len(set(seeds)) != len(seeds):
        raise RuntimeError("Batch seed collision")
    samples, totals, wickets, wins = [], {"A": [], "B": []}, {"A": [], "B": []}, Counter()
    identity = None
    first = None
    roster = None
    if contest is not None and n_sims<24:
        raise ValueError("Joint contest analysis requires at least 24 trajectories")
    for count, batch_seed in zip(sizes, seeds):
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
    np.save(path, samples, allow_pickle=False)
    report = {**report, "sample_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    target = output/"report.json"
    target.write_text(json.dumps(report, allow_nan=False, sort_keys=True), encoding="utf-8")
    return report
