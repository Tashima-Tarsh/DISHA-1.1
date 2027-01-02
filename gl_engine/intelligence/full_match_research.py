"""Paired full-match holdout execution for men's BBL research fixtures."""
from datetime import date
import json
import zipfile
from pathlib import Path

import numpy as np


from .pipeline import research_match
from .full_match_evaluation import outcome_metrics, winner_probabilities
from ..historical_replay import replay_match


def fixture_parts(match):
    if match.get("outcome", {}).get("method") or match.get("result") == "no result":
        raise ValueError("DLS/no-result fixtures excluded")
    teams = match["teams"]
    if len(teams) != 2 or set(match["squads"]) != set(teams) or any(len(match["squads"][team]) != 11 for team in teams):
        raise ValueError("Two eleven-player squads required; substitute/supersub records are not confirmed XI")
    first = match["toss"]["winner"] if match["toss"]["decision"] == "bat" else next(team for team in teams if team != match["toss"]["winner"])
    second = next(team for team in teams if team != first)
    return match["squads"][first], match["squads"][second]


def observed_result(document, match_id):
    replay = replay_match(document)
    innings = replay["innings"]
    if len(innings) < 2:
        raise ValueError("Two completed innings required")
    winner = "B" if innings[1]["runs"] >= innings[0]["runs"] + 1 else "TIE" if innings[1]["runs"] == innings[0]["runs"] else "A"
    if winner == "TIE":
        outcome = document["info"].get("outcome", {})
        if outcome.get("result") == "super_over":
            declared = outcome.get("winner")
            if declared in document["info"].get("teams", []):
                winner = declared
    return {"match_id": match_id, "team_totals": {"A": innings[0]["runs"], "B": innings[1]["runs"]},
            "wickets": {"A": innings[0]["wickets"], "B": innings[1]["wickets"]},
            "winner": winner}



def attack_for_side(side, opposing, evidence, model):
    ids = [p["id"] for p in side]
    # Do not require non-bowlers to have full-innings workload. Select candidates
    # from model coverage and observed workload, with a declared population prior.
    _, observed = evidence.opportunities(ids, [p["id"] for p in opposing], all_observed_innings=True)
    covered = [p for p in side if f"bowler={p['id']}" in model.index]
    if len(covered) < 5:
        raise ValueError("Insufficient model coverage for legal bowling attack")
    population = {pid: (evidence.data["players"].get(pid, {}).get("legal_balls", 0) / max(1, evidence.data["players"].get(pid, {}).get("bowl_innings", 0))) for pid in ids}
    nonzero = [value for value in population.values() if value > 0]
    fallback = float(np.median(nonzero)) if nonzero else 18.0
    weights = {p["id"]: float(max(observed[ids.index(p["id"])], 0.25 * fallback)) for p in covered}
    # Caller-attested attack includes at least five legally covered candidates;
    # sparse history is labelled and shrunk rather than discarded.
    return covered, weights


def opportunity_matrix(side, opposing, evidence, weights, attack):
    """Map observed workload evidence to the existing simulator opportunity schema."""
    ids = [player["id"] for player in side]
    logits, _ = evidence.opportunities(ids, [player["id"] for player in opposing], all_observed_innings=True)
    if len(logits) != 11 or any(len(row) != 11 for row in logits):
        raise ValueError("Invalid batting opportunity matrix")
    if len(weights) != len(attack):
        raise ValueError("Bowling weights do not align with attack")
    bowling_weights = [float(weights[player["id"]]) for player in attack]
    if len(bowling_weights) != len(attack):
        raise ValueError("Bowling weights do not align with attack")
    return {"batting_logits": logits, "bowling_weights": bowling_weights}


def source_document(zip_path, match_id):
    """Load one unchanged source scorecard from ZIP or raw JSON directory."""
    path = Path(zip_path)
    if path.is_dir():
        document = json.loads((path / (str(match_id) + ".json")).read_text())
    else:
        with zipfile.ZipFile(path) as archive:
            document = json.loads(archive.read(str(match_id) + ".json"))
    document["match_id"] = str(match_id)
    return document


def optimizer_analysis(result):
    """Convert holdout prediction map to the existing lineup optimizer contract."""
    players = []
    for pid, stats in result["prediction"]["players"].items():
        players.append({"id": pid, "name": pid, "side": stats["side"],
                        "mean": stats["mean"], "variance": stats["variance"],
                        "quantiles": stats["quantiles"]})
    return {"research_only": True,
            "player_ids": list(result["prediction"]["players"]),
            "analysis_id": "holdout-" + result["observed"]["match_id"],
            "n_sims": result["prediction"]["n_sims"],
            "players": players, "covariance": result["prediction"]["covariance"]}


def evaluate_fixture(document, *, model, identity_evidence, n_sims=25, seed=42, source_players=None, calibration=None, use_opportunities=True, confirmed_batting_order=None, playing_xi=None, include_samples=False):
    """Simulate using a historical XI but no target-match outcomes as features."""
    match = document["info"]
    fixture_date = date.fromisoformat(max(match["dates"]))
    if model.match_format != match.get("match_type"):
        raise ValueError("Model format does not match fixture")
    if model.artifact.get("gender") != match.get("gender"):
        raise ValueError("Model gender does not match fixture")
    fit_cutoff = model.artifact.get("full_match_fit_cutoff", model.artifact.get("as_of"))
    if fit_cutoff and fixture_date <= date.fromisoformat(fit_cutoff):
        raise ValueError("Fixture date must follow model historical fit cutoff")
    if identity_evidence.data.get("gender") != match.get("gender"):
        raise ValueError("Historical evidence gender does not match fixture")
    if identity_evidence.match_format != match.get("match_type"):
        raise ValueError("Historical evidence format does not match fixture")
    identity_evidence.require_prior(fixture_date)
    if calibration is not None:
        cutoff = calibration.get("cutoff")
        if cutoff is None:
            raise ValueError("Calibration cutoff required")
        if fixture_date <= date.fromisoformat(cutoff):
            raise ValueError("Fixture date must follow calibration cutoff")
        from .full_match_calibration import RateCalibratedDeliveryModel
        model = RateCalibratedDeliveryModel(model, calibration)

    source_match_id = str(document.get("match_id", match.get("match_id", "unknown")))

    registry = match["registry"]["people"]
    source_squads = playing_xi if playing_xi is not None else match.get("players", {})
    squads = {team: [registry[name] if playing_xi is None else name for name in names]
              for team, names in source_squads.items()}
    fixture = {"teams": match["teams"], "squads": squads,
               "toss": match["toss"], "venue": match.get("venue"),
               "outcome": match.get("outcome", {}), "result": match.get("outcome", {}).get("result")}
    a_ids, b_ids = fixture_parts(fixture)
    if source_players is None:
        source_players = {pid: {"identity": {"unique_name": name}} for name, pid in registry.items()}
    a = [{"id": pid, "name": source_players[pid].get("identity", {}).get("unique_name", pid)} for pid in a_ids]
    b = [{"id": pid, "name": source_players[pid].get("identity", {}).get("unique_name", pid)} for pid in b_ids]
    for player in a + b:
        if f"batter={player['id']}" not in model.index and not hasattr(model, "require_coverage"):
            raise ValueError("Missing baseline player coverage: " + player["id"])
    aa, aw = attack_for_side(a, b, identity_evidence, model)
    ab, bw = attack_for_side(b, a, identity_evidence, model)
    if hasattr(model, "require_coverage"):
        model.require_coverage([p["id"] for p in a + b], [p["id"] for p in aa + ab])
    opportunities = {"A": opportunity_matrix(a, b, identity_evidence, aw, aa),
                     "B": opportunity_matrix(b, a, identity_evidence, bw, ab)}
    if confirmed_batting_order is not None:
        from .live_order import apply_confirmed_batting_order, validate_confirmed_batting_order
        if not isinstance(confirmed_batting_order, dict) or set(confirmed_batting_order) != {"A", "B"}:
            raise ValueError("Confirmed batting order must be supplied for both sides")
        for side, ids in (("A", a_ids), ("B", b_ids)):
            order = validate_confirmed_batting_order(confirmed_batting_order[side], ids)
            opportunities[side]["batting_logits"] = apply_confirmed_batting_order(
                ids, opportunities[side]["batting_logits"], order)
            opportunities[side]["batting_order_source"] = "CALLER_CONFIRMED_LIVE_ORDER"
    result = research_match(a, b, delivery_model=model, bowling_attack_a=aa, bowling_attack_b=ab,
                            opportunities=opportunities if use_opportunities else None, n_sims=n_sims, seed=seed,
                            venue=fixture["venue"], match_format=model.match_format)
    prediction = {"team_totals": {side: {"mean": float(np.mean(result["team_totals"][side])),
                                         "q05": float(np.percentile(result["team_totals"][side], 5)),
                                         "q95": float(np.percentile(result["team_totals"][side], 95)),
                                         "samples": list(result["team_totals"][side])}
                                 for side in ("A", "B")},
                  "wickets": {side: {"mean": float(np.mean(result["wickets"][side])),
                                     "samples": list(result["wickets"][side])}
                              for side in ("A", "B")},
                  "winner_probabilities": winner_probabilities(result),
                  "n_sims": n_sims, "seed": seed,
                  "players": {pid: {**stats, "side": "A" if pid in a_ids else "B"} for pid, stats in result["players"].items()},
                  "covariance": result["covariance"].tolist()}
    if include_samples:
        prediction["player_ids"] = result["player_ids"]
        prediction["joint_samples"] = result["samples"].tolist()
    observed = observed_result(document, source_match_id)
    return json_safe({"prediction": prediction, "observed": observed, "model_status": "RESEARCH_UNCALIBRATED"})


def json_safe(value):
    """Convert scientific NumPy outputs to bounded JSON-compatible values."""
    import numpy as np
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {key: json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def calibrated_model_from_artifact(s3, bucket, key, incumbent):
    """Load only a checksummed pre-cutoff calibration artifact."""
    from .full_match_calibration import RateCalibratedDeliveryModel
    artifact = json.loads(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
    if artifact.get("schema_version") != "disha.full-match.bbl.calibration.v1":
        raise ValueError("Unsupported calibration artifact")
    if artifact.get("cutoff") >= incumbent.artifact["as_of"]:
        raise ValueError("Calibration chronology is not compatible with incumbent")
    return RateCalibratedDeliveryModel(incumbent, artifact["phase_targets"]), artifact


def evaluate_fixtures(documents, *, model, identity_evidence, n_sims=25, seed=42):
    predictions, actuals, excluded = [], [], []
    for match_id, document in documents:
        try:
            result = evaluate_fixture(document, model=model, identity_evidence=identity_evidence, n_sims=n_sims, seed=seed)
            predictions.append(result["prediction"])
            actuals.append(result["observed"])
        except (ValueError, RuntimeError) as exc:
            excluded.append({"match_id": match_id, "error": str(exc)})
    if not predictions:
        return {"eligible_matches": 0, "excluded": excluded}
    return {**outcome_metrics(predictions, actuals), "eligible_matches": len(predictions),
            "excluded": excluded, "predictions": predictions, "observed": actuals}
