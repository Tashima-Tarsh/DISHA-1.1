"""Research-only hierarchical empirical delivery candidate.

Design adapted from MIT-licensed CRIC-LAB (src/delivery_model.py), with DISHA's
canonical IDs, nine-event taxonomy and chronological availability controls.
One predeclared candidate is evaluated; artifacts never imply promotion.
"""
import hashlib
import json
from collections import Counter
from datetime import date

import numpy as np

from .delivery import OUTCOMES, PHASES, WICKET, _documents, _eligible, artifact_format, classify, format_phase
from .evaluation import match_bootstrap_log_loss

VERSION = "hierarchical-empirical-delivery-v1"
STATUS = "RESEARCH_CANDIDATE_NOT_PROMOTED"


def _counts(rows, keys):
    return Counter(tuple(row[key] for key in keys) for row in rows)


def _distribution(counts, prior, strength):
    values = np.asarray([counts.get(label, 0) for label in range(len(OUTCOMES))], dtype=float)
    return (values + strength * prior) / (values.sum() + strength)


def _simplex(values):
    probabilities = np.asarray(values, dtype=float)
    if (probabilities.shape != (len(OUTCOMES),) or not np.isfinite(probabilities).all()
            or (probabilities < 0).any() or probabilities.sum() <= 0):
        raise ValueError("Invalid empirical outcome distribution")
    return probabilities / probabilities.sum()


def collect(source, *, gender, match_format="T20", competition=None):
    """Extract scorecards once; frozen_rows applies availability and cutoffs."""
    if match_format != "T20":
        raise ValueError("This candidate is currently qualified for T20 research only")
    for match_id, raw in _documents(source):
        doc = json.loads(raw)
        info = doc.get("info", {})
        if not _eligible(info, gender, match_format):
            continue
        if competition is not None and info.get("event", {}).get("name") != competition:
            continue
        dates = [date.fromisoformat(value) for value in info.get("dates", [])]
        if not dates:
            raise ValueError("Match date required")
        created = doc.get("meta", {}).get("created")
        available = max(max(dates), date.fromisoformat(created)) if created else max(dates)
        people = info["registry"]["people"]
        deliveries = []
        for innings in doc["innings"]:
            if innings.get("super_over"):
                continue
            free_hit = False
            for over in innings["overs"]:
                phase = format_phase(over["over"], match_format)
                for row in over["deliveries"]:
                    outcome = classify(row)
                    if outcome is not None and not (free_hit and outcome == "WICKET"):
                        batter, bowler = people[row["batter"]], people[row["bowler"]]
                        if not batter or not bowler:
                            raise ValueError("Missing canonical player identity")
                        deliveries.append((batter, bowler, over["over"], phase, free_hit, OUTCOMES.index(outcome)))
                    extra = row.get("extras", {})
                    free_hit = "noballs" in extra or (free_hit and "wides" in extra)
        yield {"match_id": match_id, "first": min(dates), "last": max(dates),
               "available": available, "raw": raw, "deliveries": deliveries}


def frozen_rows(records, *, train_end, calibration_end):
    """Exclude cross-date and backfilled scorecards from every partition."""
    partitions = {name: [] for name in ("train", "calibration", "test")}
    excluded = 0
    for record in records:
        if record["first"] < train_end <= record["available"] or record["first"] < calibration_end <= record["available"]:
            excluded += 1
            continue
        name = "train" if record["last"] < train_end else "calibration" if record["last"] < calibration_end else "test"
        for batter, bowler, over, phase, free_hit, label in record["deliveries"]:
            partitions[name].append({"batter": batter, "bowler": bowler, "over": over,
                                     "phase": phase, "free_hit": free_hit, "label": label,
                                     "match_id": record["match_id"]})
    return partitions, excluded


def _fit(rows, *, over_strength, player_strength):
    phases = {}
    for phase in PHASES:
        counts = Counter({label: _counts(rows, ("phase", "label"))[phase, label]
                          for label in range(len(OUTCOMES))})
        if not sum(counts.values()):
            raise ValueError("Missing training phase: " + phase)
        phases[phase] = _distribution(counts, np.ones(len(OUTCOMES)) / len(OUTCOMES), 0.5)
    grouped = _counts(rows, ("phase", "over", "label"))
    overs = {}
    for (phase, over, label), count in grouped.items():
        overs.setdefault((phase, over), Counter())[label] = count
    overs = {key: _distribution(counts, phases[key[0]], over_strength) for key, counts in overs.items()}
    players = {}
    for role in ("batter", "bowler"):
        grouped = _counts(rows, ("phase", role, "label"))
        counts_by_player = {}
        for (phase, player, label), count in grouped.items():
            counts_by_player.setdefault((phase, player), Counter())[label] = count
        for (phase, player), counts in counts_by_player.items():
            posterior = _distribution(counts, phases[phase], player_strength)
            players[phase, player, role] = _simplex(posterior / phases[phase])
    return {"phases": phases, "overs": overs, "players": players}


def _predict(tables, rows):
    result = []
    for row in rows:
        phase = row["phase"]
        probabilities = tables["overs"].get((phase, row.get("over")), tables["phases"][phase]).copy()
        for role in ("batter", "bowler"):
            effect = tables["players"].get((phase, row[role], role))
            if effect is not None:
                probabilities *= effect
        probabilities = _simplex(probabilities)
        if row["free_hit"]:
            probabilities[WICKET] = 0.0
            probabilities = _simplex(probabilities)
        result.append(probabilities)
    return np.asarray(result)


def _metrics(probabilities, rows):
    labels = np.asarray([row["label"] for row in rows], dtype=int)
    one_hot = np.eye(len(OUTCOMES))[labels]
    return {"deliveries": len(rows), "matches": len({row["match_id"] for row in rows}),
            "log_loss": float(-np.log(np.clip(probabilities[np.arange(len(labels)), labels], 1e-15, 1)).mean()),
            "brier_multiclass": float(np.square(probabilities - one_hot).sum(axis=1).mean())}


def fit_candidate(records, *, train_end, calibration_end, over_strength=48.0, player_strength=120.0):
    """Fit only on train; use calibration and test for reporting, not tuning."""
    if train_end >= calibration_end:
        raise ValueError("Chronological cutoffs required")
    if any(isinstance(value, bool) or not isinstance(value, (int, float)) or not np.isfinite(value) or value <= 0
           for value in (over_strength, player_strength)):
        raise ValueError("Prior strengths must be finite positive numbers")
    rows, excluded = frozen_rows(records, train_end=train_end, calibration_end=calibration_end)
    if any(len(rows[name]) < len(OUTCOMES) for name in rows):
        raise ValueError("Insufficient chronological observations")
    if {row["label"] for row in rows["train"]} != set(range(len(OUTCOMES))):
        raise ValueError("Training outcomes are incomplete")
    tables = _fit(rows["train"], over_strength=over_strength, player_strength=player_strength)
    calibration = _predict(tables, rows["calibration"])
    probabilities = _predict(tables, rows["test"])
    global_counts = Counter(row["label"] for row in rows["train"])
    baseline_prior = np.asarray([global_counts[label] for label in range(len(OUTCOMES))], dtype=float)
    baseline_prior /= baseline_prior.sum()
    baseline = np.tile(baseline_prior, (len(rows["test"]), 1))
    for index, row in enumerate(rows["test"]):
        if row["free_hit"]:
            baseline[index, WICKET] = 0.0
            baseline[index] = _simplex(baseline[index])
    labels = np.asarray([row["label"] for row in rows["test"]], dtype=int)
    matches = [row["match_id"] for row in rows["test"]]
    phase_reports = {}
    for phase in PHASES:
        indices = [index for index, row in enumerate(rows["test"]) if row["phase"] == phase]
        if indices:
            subset = [rows["test"][index] for index in indices]
            phase_reports[phase] = _metrics(probabilities[indices], subset)
            phase_reports[phase]["frequency_baseline_log_loss"] = _metrics(baseline[indices], subset)["log_loss"]
    report = {"version": VERSION, "status": STATUS, "train_end": train_end.isoformat(),
              "calibration_end": calibration_end.isoformat(), "excluded_boundary_matches": excluded,
              "counts": {key: len(value) for key, value in rows.items()},
              "match_counts": {key: len({row["match_id"] for row in value}) for key, value in rows.items()},
              "candidate": {"over_strength": over_strength, "player_strength": player_strength,
                            "selection": "PREDECLARED_SINGLE_CANDIDATE_NO_TEST_TUNING"},
              "calibration": _metrics(calibration, rows["calibration"]),
              "test": _metrics(probabilities, rows["test"]),
              "frequency_baseline": _metrics(baseline, rows["test"]),
              "by_phase": phase_reports,
              "uncertainty_vs_frequency": match_bootstrap_log_loss(probabilities, labels, matches, baseline, repetitions=2000),
              "scope": "T20 nine-event research candidate; no fielding, full-match or contest qualification",
              "promotion": False}
    return tables, report


class HierarchicalEmpiricalDelivery:
    """Drop-in research adapter; resolved IDs may use a prior-only fallback."""
    def __init__(self, artifact):
        if artifact.get("version") != VERSION or artifact.get("status") != STATUS:
            raise ValueError("Unsupported empirical candidate")
        if artifact.get("promotion") is not False:
            raise ValueError("Research-only candidate")
        self.artifact = artifact
        self.match_format = artifact_format(artifact)
        self.contextual = False
        if self.match_format != "T20" or artifact.get("gender") not in ("male", "female"):
            raise ValueError("Invalid candidate scope")
        if not isinstance(artifact.get("coverage"), list) or any(not isinstance(pid, str) or not pid for pid in artifact["coverage"]):
            raise ValueError("Invalid canonical identity coverage")
        self.index = set(artifact["coverage"])
        if len(self.index) != len(artifact["coverage"]):
            raise ValueError("Duplicate canonical identity coverage")
        self._tables = {"phases": {}, "overs": {}, "players": {}}
        if set(artifact.get("phases", {})) != set(PHASES):
            raise ValueError("Incomplete phase evidence")
        for phase, probabilities in artifact["phases"].items():
            self._tables["phases"][phase] = _simplex(probabilities)
        for key, probabilities in artifact.get("overs", {}).items():
            phase, over = key.rsplit("|", 1)
            if phase not in PHASES or not 0 <= int(over) < 20:
                raise ValueError("Invalid over evidence")
            self._tables["overs"][phase, int(over)] = _simplex(probabilities)
        for key, probabilities in artifact.get("players", {}).items():
            phase, player, role = key.split("|", 2)
            if role not in ("batter", "bowler") or phase not in PHASES or player not in self.index:
                raise ValueError("Invalid player effect")
            self._tables["players"][phase, player, role] = _simplex(probabilities)

    def require_coverage(self, batters, bowlers):
        missing = sorted({pid for pid in list(batters) + list(bowlers) if pid not in self.index})
        if missing:
            raise ValueError("Unresolved historical identity: " + ", ".join(missing))

    def __call__(self, *, batter_id, bowler_id, phase, free_hit=False, **context):
        if phase not in PHASES:
            raise ValueError("Unknown phase")
        self.require_coverage([batter_id], [bowler_id])
        row = {"batter": batter_id, "bowler": bowler_id, "phase": phase, "free_hit": bool(free_hit)}
        return _predict(self._tables, [row])[0]

    def prime_innings(self, batters, bowlers, **context):
        self.require_coverage(batters, bowlers)


def serialize(tables, report, *, gender, records):
    rows, _ = frozen_rows(records, train_end=date.fromisoformat(report["train_end"]),
                          calibration_end=date.fromisoformat(report["calibration_end"]))
    identities = sorted({delivery[index] for record in records for delivery in record["deliveries"]
                         for index in (0, 1)})
    return {**report, "gender": gender, "match_format": "T20",
            "fit_scope": "CHRONOLOGICAL_TRAIN_ONLY",
            "evaluation_scope": "CHRONOLOGICAL_CALIBRATION_AND_FROZEN_TEST",
            "status": STATUS,
            "phases": {key: value.tolist() for key, value in tables["phases"].items()},
            "overs": {f"{phase}|{over}": value.tolist() for (phase, over), value in tables["overs"].items()},
            "players": {"|".join(key): value.tolist() for key, value in tables["players"].items()},
            "coverage": identities}


def main():
    import argparse
    from pathlib import Path
    from .delivery import save_json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive")
    parser.add_argument("output")
    parser.add_argument("--gender", required=True, choices=("male", "female"))
    parser.add_argument("--competition")
    parser.add_argument("--incumbent")
    parser.add_argument("--train-end", type=date.fromisoformat, required=True)
    parser.add_argument("--calibration-end", type=date.fromisoformat, required=True)
    parser.add_argument("--over-strength", type=float, default=48.0)
    parser.add_argument("--player-strength", type=float, default=120.0)
    arguments = parser.parse_args()
    records = list(collect(arguments.archive, gender=arguments.gender, competition=arguments.competition))
    if not records:
        raise ValueError("No eligible scorecards")
    digest = hashlib.sha256()
    if len({record["match_id"] for record in records}) != len(records):
        raise ValueError("Duplicate match ID")
    for record in sorted(records, key=lambda item: item["match_id"]):
        digest.update(record["match_id"].encode() + b"\0" + hashlib.sha256(record["raw"]).digest())
    tables, report = fit_candidate(records, train_end=arguments.train_end,
                                   calibration_end=arguments.calibration_end,
                                   over_strength=arguments.over_strength,
                                   player_strength=arguments.player_strength)
    report["archive_sha256"] = digest.hexdigest()
    report["archive_protocol"] = "ELIGIBLE_MATCHES_SORTED_MATCH_ID_NULL_SHA256_CONTENT"
    report["eligible_matches"] = len(records)
    report["code_revision"] = "a111b021c5b58b23aa757fe60af79a93c0cc3f46+working"
    report["code_files_sha256"] = {
        name: hashlib.sha256(Path(__file__).parents[1].joinpath(name).read_bytes()).hexdigest()
        for name in ("intelligence/hierarchical_delivery.py", "intelligence/delivery.py",
                     "intelligence/evaluation.py", "intelligence/pipeline.py",
                     "intelligence/pre_toss_research.py", "ball_simulator.py")}
    if arguments.incumbent:
        from .delivery import DeliveryModel
        incumbent_path = Path(arguments.incumbent)
        incumbent = DeliveryModel(json.loads(incumbent_path.read_bytes()))
        if incumbent.artifact["archive_sha256"] != report["archive_sha256"] or incumbent.artifact["gender"] != arguments.gender:
            raise ValueError("Incumbent and candidate archives or gender differ")
        test_rows, _ = frozen_rows(records, train_end=arguments.train_end,
                                   calibration_end=arguments.calibration_end)
        probabilities = []
        for row in test_rows["test"]:
            probabilities.append(incumbent(batter_id=row["batter"], bowler_id=row["bowler"],
                                            phase=row["phase"], free_hit=row["free_hit"]))
        probabilities = np.asarray(probabilities)
        labels = [row["label"] for row in test_rows["test"]]
        matches = [row["match_id"] for row in test_rows["test"]]
        report["incumbent"] = {
            "artifact_sha256": hashlib.sha256(incumbent_path.read_bytes()).hexdigest(),
            "test": _metrics(probabilities, test_rows["test"]),
            "uncertainty_vs_candidate": match_bootstrap_log_loss(
                _predict(tables, test_rows["test"]), labels, matches, probabilities, repetitions=2000)}
        report["incumbent_comparison"] = {
            "improved_over_incumbent": report["test"]["log_loss"] < report["incumbent"]["test"]["log_loss"]}
    report["candidate_baseline_comparison"] = {
        "improved_over_frequency": report["test"]["log_loss"] < report["frequency_baseline"]["log_loss"],
        "acceptance": "RESEARCH_ONLY_REQUIRES_INDEPENDENT_FUTURE_AND_FULL_MATCH_VALIDATION"}
    output = Path(arguments.output)
    if output.exists():
        raise FileExistsError("Research evidence is immutable")
    save_json(output, serialize(tables, report, gender=arguments.gender, records=records))
    print(json.dumps({"status": STATUS, "output": str(output), "test": report["test"],
                      "frequency_baseline": report["frequency_baseline"],
                      "improved_over_frequency": report["candidate_baseline_comparison"]["improved_over_frequency"],
                      "promotion": False}, allow_nan=False))


if __name__ == "__main__":
    main()
