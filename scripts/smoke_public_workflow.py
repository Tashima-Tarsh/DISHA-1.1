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


def run_smoke(base, *, attempts=3, matchday_request=None):
    if not 1 <= attempts <= 20:
        raise ValueError("Attempts must be 1-20")
    observations = []
    for attempt in range(attempts):
        started = time.monotonic()
        status, catalog = call(f"{base}/fixtures")
        assert status == 200 and isinstance(catalog.get("matches"), list)
        observations.append({"attempt": attempt + 1, "status": status, "matches": len(catalog["matches"]),
                             "seconds": round(time.monotonic() - started, 2), "partial_outage": catalog.get("partial_outage")})
    status, readiness = call(f"{base}/readiness")
    assert status == 200 and readiness.get("status") == "GRAND_LEAGUE_ENGINE_READY"
    status, ownership = call(f"{base}/ownership/estimation-status")
    assert status == 200 and ownership.get("actual_ownership_calibrated") is False
    status, evidence = call(f"{base}/evidence/query", {"question":"DP Hughes observed batting record", "limit":1})
    assert (status == 200 and evidence.get("status") == "EVIDENCE_FOUND"
            and evidence.get("retrieval_backend") == "FAISS_INDEX_FLAT_IP_COSINE"
            and evidence.get("documents") and evidence.get("citations"))
    result = {"transport": observations, "readiness": readiness["status"],
              "ownership_status": ownership["status"],
              "evidence_rag": {"status":evidence["status"], "backend":evidence["retrieval_backend"],
                               "citations":len(evidence["citations"])}}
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
    parser.add_argument("--matchday-request", help="Preserved fully covered BBL request JSON")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    request = json.load(open(args.matchday_request)) if args.matchday_request else None
    result = run_smoke(args.base, attempts=args.attempts, matchday_request=request)
    with open(args.output, "w") as handle:
        json.dump(result, handle, indent=2)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
