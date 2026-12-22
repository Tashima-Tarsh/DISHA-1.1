"""Trajectory scenario classification from simulator delivery ledgers.

Labels are descriptive functions of one simulated innings trajectory
(overlapping allowed). Thresholds are CONFIGURABLE defaults, not learned
values: learning them requires held-out trajectories, which callers must
supply. Controlled fixtures in tests are never production samples.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class ScenarioThresholds:
    powerplay_domination_runs: int = 50      # in first 36 legal balls
    powerplay_collapse_wickets: int = 3
    middle_accel_runs_per_over: float = 9.0
    middle_collapse_wickets: int = 3         # in overs 7-15 window
    death_accel_runs_per_over: float = 11.0
    death_collapse_wickets: int = 3          # in overs 16-20 window
    consecutive_wickets: int = 2
    close_finish_margin: int = 5             # runs, at innings end vs target-1


def windows(deliveries):
    """runs/wickets in legal-ball windows 6/12/18/36/60 from a delivery ledger."""
    out = {}
    legal = [d for d in deliveries if d.get("legal_after", d.get("legal_before", 0)) > d.get("legal_before", 0)]
    total_runs = total_wkts = 0
    seen = 0
    snaps = []
    for d in deliveries:
        if d.get("legal_after", 0) > d.get("legal_before", 0):
            seen = d["legal_after"]
            total_runs = d.get("runs_after", total_runs)
            total_wkts = d.get("wickets_after", total_wkts)
            snaps.append((seen, total_runs, total_wkts))
    for k in (6, 12, 18, 36, 60):
        s = next((x for x in snaps if x[0] >= k), snaps[-1] if snaps else (0, 0, 0))
        out[f"first_{k}_legal_balls"] = {"legal_balls": s[0], "runs": s[1], "wickets": s[2],
                                         "reached": bool(snaps and snaps[-1][0] >= k)}
    return out


def classify_innings(deliveries, *, target=None, thresholds=ScenarioThresholds()):
    """Return overlapping scenario labels + window snapshots for one innings."""
    labels = set()
    win = windows(deliveries)
    pp = win["first_36_legal_balls"]
    if pp["reached"] or win["first_60_legal_balls"]["legal_balls"] >= 36:
        if pp["runs"] >= thresholds.powerplay_domination_runs and pp["wickets"] <= 1:
            labels.add("powerplay_domination")
        if pp["wickets"] >= thresholds.powerplay_collapse_wickets:
            labels.add("powerplay_collapse")
    # phase windows by legal-ball index: PP 1-36, middle 37-90, death 91-120
    def phase_stats(lo, hi):
        runs = wkts = balls = 0
        prev_r = prev_w = 0
        for d in deliveries:
            la = d.get("legal_after", 0)
            if lo < la <= hi and la > d.get("legal_before", 0):
                balls += 1
                runs += d.get("runs_after", 0) - prev_r
                wkts += d.get("wickets_after", 0) - prev_w
            if la <= hi:
                prev_r, prev_w = d.get("runs_after", prev_r), d.get("wickets_after", prev_w)
        return runs, wkts, balls

    mr, mw, mb = phase_stats(36, 90)
    dr, dw, db = phase_stats(90, 120)
    if mb >= 30:
        if mw >= thresholds.middle_collapse_wickets:
            labels.add("middle_collapse")
        elif mr / (mb / 6) >= thresholds.middle_accel_runs_per_over:
            labels.add("middle_acceleration")
            labels.add("middle_consolidation")
        else:
            labels.add("middle_consolidation")
    if db >= 12:
        if dw >= thresholds.death_collapse_wickets:
            labels.add("death_collapse")
        elif dr / (db / 6) >= thresholds.death_accel_runs_per_over:
            labels.add("death_acceleration")
    # consecutive wickets among legal deliveries
    run = best = 0
    for d in deliveries:
        if d.get("wickets_after", 0) > d.get("wickets_before", 0):
            run += 1; best = max(best, run)
        elif d.get("legal_after", 0) > d.get("legal_before", 0):
            run = 0
    if best >= thresholds.consecutive_wickets:
        labels.add("consecutive_wickets")
    if deliveries and max(d.get("wickets_after", 0) for d in deliveries) >= 1:
        last_wkt_ball = max((d.get("legal_after", 0) for d in deliveries if d.get("wickets_after", 0) > d.get("wickets_before", 0)), default=0)
        if d_last := deliveries[-1]:
            if d_last.get("wickets_after", 0) < 10 and (d_last.get("legal_after", 0) - last_wkt_ball) >= 24:
                labels.add("wicketless_partnership")
    final = deliveries[-1] if deliveries else {}
    if target is not None:
        need = target - final.get("runs_after", 0)
        balls_left = 120 - final.get("legal_after", 0)
        wkts_left = 10 - final.get("wickets_after", 0)
        if final.get("runs_after", 0) >= target and balls_left > 60:
            labels.add("early_chase_termination")
        if final.get("wickets_after", 0) >= 10 and final.get("runs_after", 0) < target:
            labels.add("failed_chase_all_out")
        if abs(need) <= thresholds.close_finish_margin or need == 1:
            labels.add("close_finish")
        if balls_left > 0 and wkts_left > 0 and final.get("runs_after", 0) < target:
            labels.add("chase_pressure")
    return {"labels": sorted(labels), "windows": win,
            "phase_runs_wickets": {"middle": [mr, mw], "death": [dr, dw]},
            "thresholds": thresholds.__dict__,
            "status": "DESCRIPTIVE_LABELS_NOT_LEARNED_THRESHOLDS"}


def classify_scenarios(deliveries, *, target=None, thresholds=ScenarioThresholds()):
    return classify_innings(deliveries, target=target, thresholds=thresholds)


def learned_thresholds(document_sources=(), *, artifact_path=None):
    """Load fitted thresholds artifact, or fit from archives via venue_conditions.

    Returns ScenarioThresholds with learned values when fitted; falls back to
    documented defaults only when no archive is supplied.
    """
    import json
    from pathlib import Path
    if artifact_path and Path(artifact_path).exists():
        vals = json.loads(Path(artifact_path).read_text())["thresholds"]
        return ScenarioThresholds(**{k: vals[k] for k in ScenarioThresholds.__dataclass_fields__ if k in vals})
    if document_sources:
        from .venue_conditions import load_documents, learn_scenario_thresholds
        docs = []
        for s in document_sources:
            docs.extend(load_documents(s))
        vals = learn_scenario_thresholds(docs)["thresholds"]
        return ScenarioThresholds(**{k: vals[k] for k in ScenarioThresholds.__dataclass_fields__ if k in vals})
    return ScenarioThresholds()
