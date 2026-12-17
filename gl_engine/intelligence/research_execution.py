"""Authenticated canonical-warehouse research execution for production."""
from datetime import date
import hashlib
import json
import numpy as np

from .warehouse import CricketEvidenceWarehouse
from .delivery import load_model
from .evidence import load_evidence
from .population_prior import PopulationColdStart
from .delivery import FORMAT_OVERS


def _player(name, pid):
    return {"id": pid, "name": name, "role": "WK" if "(wk)" in name.lower() else "BAT"}
from ..ball_simulator import BallByBallGenerativeSimulator


def fantasy_summary(result, sides):
    """Bind aligned partial-score samples to the exact historical XI by registry ID."""
    ids = result["player_ids"]
    roster = {p["id"]: (p["name"], side) for side, team in zip(("A", "B"), sides) for p in team}
    samples = np.asarray(result["samples"], dtype=float)
    if (len(sides) != 2 or any(len(team) != 11 for team in sides)
            or len(ids) != 22 or len(roster) != 22 or set(ids) != set(roster)
            or samples.ndim != 2 or samples.shape[1] != 22 or not len(samples)
            or not np.isfinite(samples).all()):
        raise ValueError("Invalid aligned XI fantasy samples")
    many = len(samples) > 1
    players = []
    for pid, col in zip(ids, samples.T):
        name, side = roster[pid]
        players.append(dict(id=pid, name=name, side=side, mean=float(col.mean()),
                            quantiles=np.quantile(col, [.1, .5, .9]).tolist(),
                            mcse=float(col.std(ddof=1) / np.sqrt(len(col))) if many else None))
    return dict(players=players, player_ids=ids, rule_version=result["rule_version"],
                covariance=np.cov(samples, rowvar=False).tolist() if many else [],
                research_only=True, live_xi_verified=False, full_fantasy_calibrated=False,
                rank_probability=None, contest_field_status="UNCALIBRATED")


def execute_research(s3, bucket, request, owner):
    """Execute an evidence-gated historical research simulation, not a certified forecast."""
    import traceback
    try:
        return _execute_research(s3, bucket, request, owner)
    except Exception:
        traceback.print_exc()
        raise


def _execute_research(s3, bucket, request, owner):
    if not isinstance(request, dict):
        raise ValueError("Research request object required")
    fixture = request.get("fixture")
    model_key = request.get("model_key")
    evidence_key = request.get("evidence_key")
    if not isinstance(fixture, str) or not fixture.endswith(".json"):
        raise ValueError("Fixture object key required")
    if not isinstance(model_key, str) or not model_key.endswith(".json"):
        raise ValueError("Model object key required")
    if not isinstance(evidence_key, str) or not evidence_key.endswith(".json"):
        raise ValueError("Evidence object key required")
    cutoff = date.fromisoformat(request.get("forecast_cutoff") or request.get("match_date") or "")
    n_sims = int(request.get("n_sims", 100))
    if n_sims < 1 or n_sims > 100000:
        raise ValueError("Simulation count out of bounds")
    try:
        doc = json.loads(s3.get_object(Bucket=bucket, Key=fixture)["Body"].read())
    except Exception as exc:
        print(json.dumps({"research_get_object_error": "fixture", "bucket": bucket, "key": fixture}))
        raise
    if not isinstance(doc, dict) or not isinstance(doc.get("info"), dict):
        raise ValueError("Historical scorecard must contain an info object")
    info = doc["info"]
    if info.get("outcome", {}).get("result") == "no result":
        raise ValueError("No-result fixture is not eligible for full-match research")
    if info.get("outcome", {}).get("method") and not request.get("adjusted_fixture_model_verified"):
        raise ValueError("Adjusted/DLS fixtures require an explicitly validated adjusted-target model")
    fmt = "T20" if info.get("match_type") == "IT20" else info.get("match_type")
    if fmt not in FORMAT_OVERS or info.get("overs") != FORMAT_OVERS[fmt] or info.get("balls_per_over") != 6:
        raise ValueError("Fixture does not match supported T20/ODI/T10 overs and six-ball rules")
    if not info.get("dates") or cutoff > date.fromisoformat(min(info["dates"])):
        raise ValueError("Cutoff must not follow the fixture start date")
    registry = info["registry"]["people"]
    teams = info["teams"]
    sides = [[_player(name, registry[name]) for name in info["players"][team]] for team in teams]
    toss = info.get("toss", {})
    if toss.get("winner") in teams and toss.get("decision") in ("bat", "field"):
        first = toss["winner"] if toss["decision"] == "bat" else next(team for team in teams if team != toss["winner"])
        order = [teams.index(first), 1 - teams.index(first)]
        sides = [sides[index] for index in order]
    if len(sides) != 2 or any(len(team) != 11 for team in sides) or len({p["id"] for team in sides for p in team}) != 22:
        raise ValueError("Exactly eleven confirmed players per side required")
    warehouse = CricketEvidenceWarehouse()
    for source in request.get("sources", []):
        if not isinstance(source, str):
            raise ValueError("Source archive prefixes required")
        if source.endswith(".json"):
            try:
                warehouse.ingest(source, [(source.rsplit("/", 1)[-1][:-5], json.loads(s3.get_object(Bucket=bucket, Key=source)["Body"].read()))])
            except Exception as exc:
                print(json.dumps({"research_get_object_error": "source", "bucket": bucket, "key": source}))
                raise
            continue
        listing = s3.list_objects_v2(Bucket=bucket, Prefix=source, MaxKeys=1000)
        documents = []
        for item in listing.get("Contents", []):
            if item["Key"].endswith(".json"):
                documents.append((item["Key"].rsplit("/", 1)[-1][:-5], json.loads(s3.get_object(Bucket=bucket, Key=item["Key"])["Body"].read())))
            elif item["Key"].endswith(".zip"):
                import io, zipfile
                with zipfile.ZipFile(io.BytesIO(s3.get_object(Bucket=bucket, Key=item["Key"])["Body"].read())) as archive:
                    for name in archive.namelist():
                        if name.endswith(".json"):
                            documents.append((name.rsplit("/", 1)[-1][:-5], json.loads(archive.read(name))))
        if documents:
            warehouse.ingest(source, documents)
    historical = warehouse.retrieve(cutoff=cutoff, match_id=fixture.rsplit("/", 1)[-1][:-5],
                                   gender=info.get("gender"), match_format=fmt)
    if not historical["counts"]["eligible_matches"]:
        raise ValueError("No pre-match evidence available for this fixture")
    try:
        model = load_model_from_s3(s3, bucket, model_key)
        evidence = load_evidence_from_s3(s3, bucket, evidence_key)
    except Exception as exc:
        print(json.dumps({"research_get_object_error": "model_or_evidence", "bucket": bucket, "model_key": model_key, "evidence_key": evidence_key}))
        raise
    if getattr(model, "match_format", fmt) != fmt or model.artifact.get("gender") != info.get("gender"):
        raise ValueError("Model format/gender scope does not match fixture")
    if evidence.data.get("as_of") >= cutoff.isoformat():
        raise ValueError("Evidence must predate fixture cutoff")
    if "as_of" in model.artifact and cutoff <= date.fromisoformat(model.artifact["as_of"]):
        raise ValueError("Model must predate fixture cutoff")
    if model.artifact.get("archive_sha256") != evidence.data.get("archive_sha256") and not request.get("archive_binding_verified"):
        raise ValueError("Model/evidence archive binding must be independently verified")
    opportunities = []
    attacks = []
    for team in sides:
        ids = [player["id"] for player in team]
        logits, weights = evidence.opportunities(ids, ids, all_observed_innings=False)
        order = [pid for pid in ids if dict(zip(ids, weights)).get(pid, 0) > 0]
        order += [pid for pid in ids if pid not in order]
        weight_map = dict(zip(ids, weights))
        opportunities.append({"batting_logits": logits, "bowler_ids": order,
                              "bowling_weights": [weight_map.get(pid, 0) for pid in order]})
        attacks.append([{"id": pid, "name": next(p["name"] for p in team if p["id"] == pid)} for pid in order])
    fallback = None
    if fmt == "T20" and any(f"batter={p['id']}" not in model.index for team in sides for p in team):
        from .population_prior import population_prior
        prior = population_prior()
        if date.fromisoformat(prior["as_of"]) >= cutoff:
            raise ValueError("Population prior must predate fixture cutoff")
        fallback = PopulationColdStart(model, gender=info["gender"], resolved_ids={p["id"] for team in sides for p in team}, prior=prior)
    if fallback is None:
        fallback = model
    if hasattr(fallback, "require_coverage"):
        fallback.require_coverage([p["id"] for team in sides for p in team],
                                  [p["id"] for attack in attacks for p in attack])
    result = BallByBallGenerativeSimulator(seed=int(request.get("seed", 42)), delivery_model=fallback, match_format=fmt,
                                           venue=info.get("venue"), dismissal_model=request.get("dismissal_model"),
                                           fielding_model=request.get("fielding_model"), wicketkeeper=request.get("wicketkeeper")).simulate_match_samples(
        *sides, n_sims=n_sims, bowling_attack_a=attacks[0], bowling_attack_b=attacks[1], opportunities={"A": opportunities[0], "B": opportunities[1]},
        fielding_xi_a=[p["id"] for p in sides[0]], fielding_xi_b=[p["id"] for p in sides[1]], wicketkeeper_b=request.get("wicketkeeper_b"))
    return {**fantasy_summary(result, sides), "status": "RESEARCH_ONLY_NOT_CERTIFIED", "owner_authenticated": bool(owner),
            "fixture": fixture, "forecast_cutoff": cutoff.isoformat(), "historical_evidence": historical["counts"],
            "model_key": model_key, "simulation": {"count": len(result["samples"]),
                "legal_deliveries": sum(t["legal_balls"] for pair in result["traces"] for t in pair),
                "player_ids": result["player_ids"], "coverage": result["coverage"],
                "seed": int(request.get("seed", 42))},
            "predictions": {"mean_team_totals": [float(sum(pair[0]["runs"] for pair in result["traces"]) / len(result["samples"])),
                            float(sum(pair[1]["runs"] for pair in result["traces"]) / len(result["samples"]))]},
            "limitations": ["Research-only population prior", "No full fantasy or contest calibration", "No production certification"]}


def load_model_from_s3(s3, bucket, key):
    import tempfile
    from .delivery import load_model
    with tempfile.NamedTemporaryFile(suffix=".json") as stream:
        stream.write(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
        stream.flush()
        return load_model(stream.name)


def load_evidence_from_s3(s3, bucket, key):
    import tempfile
    from .evidence import load_evidence
    with tempfile.NamedTemporaryFile(suffix=".json") as stream:
        stream.write(s3.get_object(Bucket=bucket, Key=key)["Body"].read())
        stream.flush()
        return load_evidence(stream.name)
