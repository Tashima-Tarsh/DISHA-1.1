"""Record a reproduced BBL experiment without promoting a model.

Run on the existing AWS research host with MLflow and the preserved S3 database.
"""
import argparse
import json
from pathlib import Path
import shutil
import sqlite3


def record_bbl_reproduction(database: Path, evidence_prefix: str):
    import mlflow
    if not database.is_file():
        raise ValueError("Preserved MLflow database required")
    backup = database.with_suffix(".before-bbl-reproduction.db")
    if backup.exists():
        raise FileExistsError("Preserve the original MLflow database first")
    shutil.copyfile(database, backup)
    mlflow.set_tracking_uri("sqlite:///" + str(database))
    mlflow.set_experiment("disha-bbl-scientific")
    with mlflow.start_run(run_name="bbl_regularization_reproduction_20261216_v1") as run:
        mlflow.log_params({"seed": 42, "repetitions": 2000, "regularization_c": .01,
                           "source_archive_sha256": "6165afe97b2ea4902582046e1642026e81adc5c86ef19a57e0e2d8b83c4f7045",
                           "incumbent_sha256": "7c51d90d2c75759862dfc210d7a6e071aeb90df81c2575596574af1efc55e253",
                           "scope": "DEVELOPMENT_NOT_INDEPENDENT_CONFIRMATION"})
        mlflow.log_metrics({"incumbent_log_loss": 1.6517478544212887,
                            "baseline_log_loss": 1.6467048338819532,
                            "candidate_log_loss": 1.6244143483091762,
                            "candidate_brier": .7444194740113165,
                            "untouched_record_matches": 42, "required_matches": 80,
                            "full_match_fantasy_mae": 38.036,
                            "full_match_fantasy_rmse": 49.94817069359361})
        mlflow.set_tags({"scientific_status": "INSUFFICIENT_EVIDENCE",
                         "production_promotion": "false", "evidence_s3": evidence_prefix,
                         "full_match_fantasy_qualified": "false",
                         "independent_review": "NOT_OBTAINED_RATE_LIMIT"})
        return {"run_id": run.info.run_id, "experiment_id": run.info.experiment_id,
                "status": run.info.status, "evidence_s3": evidence_prefix}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--evidence-prefix", required=True)
    args = parser.parse_args()
    print(json.dumps(record_bbl_reproduction(args.database, args.evidence_prefix)))


if __name__ == "__main__":
    main()
