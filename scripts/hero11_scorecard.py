"""Read-only AWS scorecard. Supply full contest_outcome evidence as TEAM_RECORD_ID.json."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from gl_engine.intelligence import research_records as records
from gl_engine.intelligence.contest_outcome import reconcile, timestamp
from gl_engine.intelligence.contest_probability import _validate_forecast_digest


def registrations(s3, bucket, owner):
    token = None
    while True:
        page = records.list_records(s3, bucket, owner, token)
        for row in page["records"]:
            doc = records.load(s3, bucket, owner, row["record_id"])
            if doc["kind"] == "forecast" and doc["report"].get("platform") == "Hero11":
                _validate_forecast_digest(doc["report"])
                if timestamp(doc["recorded_at"]) < timestamp(doc["report"]["contest_lock_at"]):
                    yield doc
        token = page["next_token"]
        if not token:
            break


def scorecard(forecasts, result):
    first = {}
    for doc in sorted(forecasts, key=lambda d: (timestamp(d["recorded_at"]), d["record_id"])):
        first.setdefault(doc["match_id"], doc)
    groups = defaultdict(list)
    for doc in first.values():
        f = doc["report"]
        size = f["expected_entries"]
        rank = result(doc)
        groups[size].append(dict(team=f["team_record_id"], match=doc["match_id"],
                                 contest=f["contest_id"], rank=rank))
    output = []
    for size, trials in sorted(groups.items()):
        total = len(trials)
        ranks = [trial["rank"] for trial in trials if trial["rank"] is not None]
        hits = sum(rank <= 10 for rank in ranks)
        missing = total - len(ranks)
        # One-sided 95% Wilson bound, conditional on independent representative trials.
        z = 1.64485362695147
        p = hits / total
        lower = (p + z*z/(2*total) - z*((p*(1-p)+z*z/(4*total))/total)**.5)/(1+z*z/total)
        output.append(dict(spots=size, registered=total, missing=missing, top_ten=hits,
                           observed_rate=None if missing else p, wilson_lower_95=None if missing else lower,
                           lower_bound_reaches_90=not missing and lower >= .90, trials=trials))
    return dict(by_spots=output, source_independently_verified=False,
                future_rank_guaranteed=False, registered_matches=len(first))


def audit(s3, bucket, owner, directory):
    def result(doc):
        f = doc["report"]
        path = directory / (f["team_record_id"] + ".json")
        if not path.exists():
            return None
        team = records.load(s3, bucket, owner, f["team_record_id"])
        analysis = records.load(s3, bucket, owner, team["forecast_id"])
        evidence = json.loads(path.read_text())
        if (doc["forecast_id"] != team["record_id"] or doc["match_id"] != team["match_id"]
                or f["contest_id"] != evidence["contest_id"] or f["expected_entries"] != evidence["expected_entries"]
                or f["lineup"]["captain_id"] != evidence["target_lineup"]["captain_id"]
                or f["lineup"]["vice_captain_id"] != evidence["target_lineup"]["vice_captain_id"]
                or sorted(f["lineup"]["player_ids"]) != sorted(evidence["target_lineup"]["player_ids"])):
            raise ValueError("Forecast and supplied result disagree")
        return reconcile(team, analysis, evidence)["rank"]
    return scorecard(registrations(s3, bucket, owner), result)


if __name__ == "__main__":
    import boto3
    parser = argparse.ArgumentParser()
    parser.add_argument("bucket")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--owner", default=records.PUBLIC_OWNER)
    args = parser.parse_args()
    print(json.dumps(audit(boto3.client("s3"), args.bucket, args.owner, args.directory), indent=2))
