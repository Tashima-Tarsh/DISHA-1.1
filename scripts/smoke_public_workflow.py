#!/usr/bin/env python3
"""Repeatable public transport and model-covered matchday→lineup smoke test.

Readiness/catalog are read-only. The optional integration path writes only clearly
labeled public research records using caller-attested historical evidence. It never
enters a contest, changes a model or asserts predictive/rank calibration.
"""
import argparse
import json
import time
import urllib.error
import urllib.parse
import urllib.request


def call(url, body=None, timeout=40):
    request = urllib.request.Request(
        url, data=None if body is None else json.dumps(body).encode(),
        headers={} if body is None else {"Content-Type": "application/json"},
        method="GET" if body is None else "POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.status, json.load(response)


def run_smoke(base, *, attempts=3, matchday_request=None, expected_revision=None):
    if not 1 <= attempts <= 20:
        raise ValueError("Attempts must be 1-20")
    if expected_revision is not None:
        if len(expected_revision) != 40 or any(c not in "0123456789abcdef" for c in expected_revision):
            raise ValueError("Expected revision must be a full lowercase Git commit SHA")
        status, published = call(urllib.parse.urljoin(base, "/release.json"))
        assert status == 200 and published.get("source_revision") == expected_revision, "Frontend revision mismatch"
    observations = []
    for attempt in range(attempts):
        started = time.monotonic()
        status, catalog = call(f"{base}/fixtures")
        assert status == 200 and isinstance(catalog.get("matches"), list)
        observations.append({"attempt": attempt + 1, "status": status, "matches": len(catalog["matches"]),
                             "seconds": round(time.monotonic() - started, 2), "partial_outage": catalog.get("partial_outage")})
    status, readiness = call(f"{base}/readiness?specialists=1")
    assert status == 200 and readiness.get("status") == "GRAND_LEAGUE_ENGINE_READY"
    expected_cohorts = {"male_T20", "female_T20", "male_ODI", "female_ODI"}
    assert set(readiness.get("model_artifacts", {})) == expected_cohorts
    assert all(item.get("available") is True for item in readiness["model_artifacts"].values())
    status, candidates = call(f"{base}/model-candidates")
    assert status == 200 and candidates.get("models"), "Missing model candidates"
    worker = candidates.get("specialist_worker", {})
    assert worker.get("worker_online") is True, "Specialist worker offline"
    cohorts = worker.get("cohorts", {})
    assert set(cohorts) == {"t20-male", "t20-female", "odi-male", "odi-female"}
    assert all(item.get("status") == "verified_bundle" for item in cohorts.values()), "Unverified specialist bundle"
    status, ownership = call(f"{base}/ownership/estimation-status")
    assert status == 200 and ownership.get("actual_ownership_calibrated") is False
    status, evidence = call(f"{base}/evidence/query", {"question":"DP Hughes observed batting record", "player_id":"f3982af9", "limit":1, "include_source_history":True})
    assert (status == 200 and evidence.get("status") == "EVIDENCE_FOUND"
            and evidence.get("retrieval_backend") == "FAISS_INDEX_FLAT_IP_COSINE"
            and evidence.get("documents") and evidence.get("citations")
            and evidence["documents"][0].get("player_id") == "f3982af9"
            and evidence["documents"][0].get("source_sha256")
            and evidence["documents"][0]["source_sha256"] == evidence["citations"][0].get("source_sha256")
            and evidence.get("llm_used") is False)
    history = evidence.get("source_history", {})
    players = history.get("players", [])
    assert (history.get("status") == "CHECKSUM_BOUND_SOURCE_HISTORY"
            and history.get("source_manifest_sha256") == evidence["citations"][0]["source_sha256"]
            and players and players[0].get("player_id") == "f3982af9"
            and players[0].get("match_references")
            and players[0]["match_references"][0].get("source_scorecard_sha256"))
    result = {"transport": observations, "readiness": readiness["status"],
              "ownership_status": ownership["status"],
              "frontend_revision_verified": expected_revision,
              "specialist_worker": {"online": True, "verified_cohorts": sorted(cohorts)},
              "evidence_rag": {"status":evidence["status"], "backend":evidence["retrieval_backend"],
                               "citations":len(evidence["citations"]), "source_coverage":history.get("coverage")}}
    if matchday_request:
        request = matchday_request
        request["save"] = True
        status, analysis = call(f"{base}/bbl/matchday", request, timeout=90)
        assert status == 200 and analysis.get("audited_innings") == 2 * analysis.get("n_sims")
        analysis_id = analysis["storage"]["record_id"]
        lineup_body = {"analysis_id": analysis_id, "pool": request["pool"], "rules": request["rules"], "mode": "GL_JOINT"}
        status, lineup = call(f"{base}/lineup", lineup_body, timeout=90)
        assert status == 200 and lineup["constraints_verified"] is True
        assert len(lineup["players"]) == 11 and len({p["id"] for p in lineup["players"]}) == 11
        assert lineup["captain"] != lineup["vice_captain"] and lineup["rank_probability"] is None
        for kind, record_id in [("analysis", analysis_id), ("team", lineup["storage"]["record_id"])]:
            status, record = call(f"{base}/record?{urllib.parse.urlencode({'id': record_id})}")
            assert status == 200 and record["record_id"] == record_id and record["kind"] == kind
            assert "request" in record and "report" in record
        result["workflow"] = {"status": "PASS", "analysis_id": analysis_id,
                              "team_id": lineup["storage"]["record_id"], "credits": lineup["credits"],
                              "audited_innings": analysis["audited_innings"],
                              "evidence_retrieved": ["analysis", "team"]}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="https://disha1-1.thenitishkr.in/api/model")
    parser.add_argument("--attempts", type=int, default=3)
    parser.add_argument("--expected-revision", help="Verify the published frontend matches this exact Git SHA")
    parser.add_argument("--matchday-request", help="Preserved fully covered BBL request JSON")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    request = json.load(open(args.matchday_request)) if args.matchday_request else None
    result = run_smoke(args.base, attempts=args.attempts, matchday_request=request, expected_revision=args.expected_revision)
    with open(args.output, "w") as handle:
        json.dump(result, handle, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
