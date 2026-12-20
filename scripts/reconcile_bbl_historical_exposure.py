"""Reconcile historical reconstruction with the immutable exposure inventory.

No match outcomes, simulations, forecasts or model artifacts are evaluated.
Source membership is a conservative risk flag, never proof of actual use or
non-use. Unreconciled rows are not qualified.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def reconcile(index, manifest, exposure):
    if manifest["archive_sha256"] != exposure["latest_archive_sha256"]:
        raise ValueError("Archive provenance differs")
    historic = {row["match_id"]: row for row in index}
    audited = {row["match_id"]: row for row in exposure["matches"]}
    if len(historic) != len(index) or len(audited) != len(exposure["matches"]):
        raise ValueError("Duplicate match IDs")
    if historic.keys() != audited.keys() or len(historic) != manifest["matches"]:
        raise ValueError("Match inventories differ")
    rows = []
    for mid in sorted(historic, key=lambda mid: (historic[mid]["date"], mid)):
        h, a = historic[mid], audited[mid]
        if h["scorecard_sha256"] != a["raw_sha256"]:
            raise ValueError(f"Scorecard hash mismatch: {mid}")
        if h["date"] != max(a["dates"]):
            raise ValueError(f"Fixture date mismatch: {mid}")
        membership = bool(a["source_exposure"])
        expected = ("POTENTIALLY_EXPOSED" if membership
                    else "UNRECONCILED_NOT_CONFIRMED_UNTOUCHED")
        if a["disposition"] != expected:
            raise ValueError(f"Unexpected exposure disposition: {mid}")
        rows.append({
            "match_id": mid,
            "date": h["date"],
            "season": h["season"],
            "scorecard_sha256": a["raw_sha256"],
            "historical_leaderboard_status": h["status"],
            "exposure_disposition": a["disposition"],
            "prior_source_membership_count": len(a["source_exposure"]),
            "prior_source_memberships": a["source_exposure"],
            "independent_qualification": False,
            "independent_qualification_reason":
                ("Prior source membership requires complete exposure provenance"
                 if membership else "Non-use is not independently attested"),
        })
    cross_tab = Counter((r["exposure_disposition"], r["historical_leaderboard_status"])
                        for r in rows)
    return {
        "schema_version": "disha.bbl.historical-exposure-reconciliation.v1",
        "archive_sha256": manifest["archive_sha256"],
        "dream11_scoring_profile": manifest["score_profile"],
        "verified_match_ids": len(rows),
        "verified_scorecard_hashes": len(rows),
        "cross_tab": [{"exposure_disposition": k[0], "leaderboard_status": k[1],
                       "count": v} for k, v in sorted(cross_tab.items())],
        "historical_only": True,
        "independent_qualification_count": 0,
        "qualification_count_increment": 0,
        "scope": "No non-use attestation; source membership is not proof of use",
        "matches": rows,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("index", type=Path)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("exposure", type=Path)
    parser.add_argument("output_directory", type=Path)
    args = parser.parse_args()
    result = reconcile(*(json.loads(p.read_text()) for p in
                        (args.index, args.manifest, args.exposure)))
    result["input_sha256"] = {p.name: digest(p) for p in
                              (args.index, args.manifest, args.exposure)}
    args.output_directory.mkdir(parents=True, exist_ok=True)
    with (args.output_directory / "match_exposure_ledger.json").open("x") as f:
        json.dump(result, f, indent=2)
    with (args.output_directory / "match_exposure_ledger.csv").open("x", newline="") as f:
        columns = [k for k in result["matches"][0] if k != "prior_source_memberships"]
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(result["matches"])
    print(json.dumps({k: v for k, v in result.items() if k != "matches"}, indent=2))


if __name__ == "__main__":
    main()
