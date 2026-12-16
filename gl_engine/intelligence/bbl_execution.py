"""Men's BBL historical-fixture execution with cutoff-safe evidence provenance.

The incumbent delivery artifact remains the baseline. BBL evidence is retrieved
and bound for research context; the rejected conditional model is not promoted.
"""
from datetime import date
import json

from .delivery import load_model, save_json
from .evidence import HistoricalEvidence, normalized
from .bbl_simulation import build_evidence
from .pipeline import Fixture, research_match, model_metadata

from .bbl_research import read as read_bbl


def match_record(s3, bucket, key, match_id):
    return read_bbl(s3, bucket, key, match_id=match_id)["match"]


def names_for_ids(players, ids):
    result = []
    for pid in ids:
        record = players[pid]
        identity = record.get("identity") or {}
        result.append({"id": pid, "name": identity.get("unique_name") or identity.get("name") or pid})
    return result


def fixture_from_match(match, players):
    first = match["toss"]["winner"] if match["toss"]["decision"] == "bat" else next(team for team in match["teams"] if team != match["toss"]["winner"])
    second = next(team for team in match["teams"] if team != first)
    return Fixture(match_id=match["match_id"], match_date=match["date"], gender="male", format="T20",
                   venue=match["venue"], source="Cricsheet BBL source-listed XI and toss; XI independently unconfirmed",
                   xi_status="source_reported_xi", xi_confirmed=True, batting_first_confirmed=True,
                   team_a=names_for_ids(players, match["squads"][first]),
                   team_b=names_for_ids(players, match["squads"][second]))


def bbl_evidence_bundle(s3, bucket, key, before):
    prefix = key.rsplit("/", 1)[0]
    evidence = json.loads(s3.get_object(Bucket=bucket, Key=prefix + "/evidence.json")["Body"].read())
    deliveries = json.loads(s3.get_object(Bucket=bucket, Key=prefix + "/deliveries.json")["Body"].read())
    return build_evidence(evidence["match_index"], deliveries, before=before)


def execute_historical(s3, *, bucket, evidence_key, match_id, model, identity_evidence, before, n_sims=25, seed=42):
    """Execute a historical BBL fixture using no information from its outcome."""
    if not isinstance(before, date):
        raise TypeError("Cutoff must be a date")
    match = match_record(s3, bucket, evidence_key, match_id)
    if str(model.artifact["as_of"]) >= before.isoformat() or str(identity_evidence.data["as_of"]) >= before.isoformat():
        raise ValueError("Model/evidence chronology is not cutoff-safe")
    fixture = fixture_from_match(match, json.loads(s3.get_object(Bucket=bucket, Key=evidence_key.rsplit("/", 1)[0] + "/players.json")["Body"].read()))
    if fixture.match_date != before:
        raise ValueError("Cutoff must equal fixture date")
    evidence = bbl_evidence_bundle(s3, bucket, evidence_key, before)
    ids = [pid for side in match["squads"].values() for pid in side]
    for pid in ids:
        if f"batter={pid}" not in model.index:
            raise ValueError("Missing baseline player coverage: " + pid)
    a, b = [p.model_dump() for p in fixture.team_a], [p.model_dump() for p in fixture.team_b]
    # Use observed incumbent workload evidence, not a replacement conditional
    # delivery model. Any unknown attack is explicitly rejected by the baseline.
    attacks = []
    for side in (a, b):
        ids = [p["id"] for p in side]
        weights = []
        for pid in ids:
            stats = identity_evidence.data["players"].get(pid, {})
            n, balls = stats.get("bowl_innings", 0), stats.get("legal_balls", 0)
            weights.append(balls / n if n else 0.)
        selected = [pid for pid, weight in zip(ids, weights) if weight > 0]
        if len(selected) < 5:
            raise ValueError("Insufficient pre-match bowling workload")
        attacks.append([next(p for p in side if p["id"] == pid) for pid in selected])
    # Keep the baseline model; conditional candidate remains rejected by the
    # representative team-total evidence. BBL evidence is persisted separately.
    result = research_match(a, b, delivery_model=model, bowling_attack_a=attacks[0], bowling_attack_b=attacks[1],
                            n_sims=n_sims, seed=seed, venue=fixture.venue)
    report = {"schema_version": "disha.bbl.research-analysis.v1", "status": "RESEARCH_ONLY_NOT_CERTIFIED",
              "research_only": True, "match_id": match_id, "fixture": fixture.model_dump(mode="json"),
              "model": model_metadata(model), "n_sims": n_sims, "seed": seed,
              "source_evidence": {"archive_sha256": evidence["archive_sha256"], "cutoff": evidence["cutoff"],
                                  "matches": evidence["matches"], "included_deliveries": evidence["included_deliveries"],
                                  "history_binding": "PRE_MATCH_ONLY", "scientific_status": "NOT_CERTIFIED",
                                  "auxiliary_history_used_by_model": False},
              "player_ids": result["player_ids"], "covariance": result["covariance"].tolist(),
              "joint_statistics": result["joint_statistics"],
              "players": [{"id": p["id"], "name": p["name"], "side": "A" if p in a else "B",
                           "mean": result["players"][p["id"]]["mean"], "variance": result["players"][p["id"]]["variance"],
                           "quantiles": result["players"][p["id"]]["quantiles"].tolist(),
                           "evidence_status": "OBSERVED_BBL_HISTORY" if p["id"] in evidence["players"] else "COLD_START_POPULATION_FALLBACK"}
                          for p in a + b],
              "team_totals": {"A": {"mean": sum(result["players"][p["id"]]["mean"] for p in a)},
                              "B": {"mean": sum(result["players"][p["id"]]["mean"] for p in b)}},
              "trajectories": {"team_totals": result["team_totals"], "wickets": result["wickets"]},
              "scientific": {"conditional_team_total_model": "REJECTED_REPRESENTATIVE_HOLDOUT",
                             "fantasy_holdout": "PROMISING_RESEARCH_NOT_CERTIFIED",
                             "contest_field": "UNCALIBRATED",
                             "team_total_calibration": "NOT_QUALIFIED; simulated totals may be incoherent with observed BBL distributions"},
               "player_evidence": [{"id": p["id"], "matches": evidence["players"].get(p["id"], {}).get("matches", 0),
                                     "history_used": p["id"] in evidence["players"],
                                     "fallback": p["id"] not in evidence["players"],
                                     "source": "Cricsheet BBL before " + before.isoformat()} for p in a + b],
              "venue_evidence": {"venue": fixture.venue, "cutoff": evidence["cutoff"],
                                 "phase_delivery_counts": evidence["venues"].get(fixture.venue, {}),
                                 "source": "Cricsheet BBL pre-cutoff delivery ledger",
                                  "pitch_condition": "NOT VERIFIED", "boundary_dimensions": "NOT VERIFIED", "weather": "NOT VERIFIED"}}
    return report
