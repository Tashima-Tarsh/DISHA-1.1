"""Record an evaluated bounded AWS training artifact without promotion."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil


def record(database: Path, manifest: dict):
    import mlflow
    required = {"code_revision", "source_archive_sha256", "model_sha256", "evidence_sha256", "model_metrics", "counts", "fit_iterations"}
    if not required <= manifest.keys() or manifest.get("promotion") is not False:
        raise ValueError("Complete non-promotion training manifest required")
    backup = database.with_suffix(".before-bounded-training.db")
    if backup.exists():
        raise FileExistsError("Preserve the prior MLflow database first")
    shutil.copyfile(database, backup)
    mlflow.set_tracking_uri("sqlite:///" + str(database))
    mlflow.set_experiment("disha-bbl-scientific")
    with mlflow.start_run(run_name="bounded_delivery_training_52d9ccac_20261216") as run:
        mlflow.log_params({"code_revision": manifest["code_revision"],
                           "source_archive_sha256": manifest["source_archive_sha256"],
                           "model_sha256": manifest["model_sha256"],
                           "evidence_sha256": manifest["evidence_sha256"],
                           "fit_iterations": manifest["fit_iterations"],
                           "scope": "DELIVERY_MODEL_EVALUATED_NOT_CERTIFIED"})
        for partition, values in manifest["model_metrics"].items():
            for key, value in values.items():
                mlflow.log_metric(partition + "_" + key, value)
        mlflow.set_tags({"scientific_status": "INSUFFICIENT_EVIDENCE",
                         "production_promotion": "false", "full_fantasy_calibrated": "false",
                         "independent_verifier": "ses_d7f33f20cffeFP5n8iC96O4sOb"})
        return {"experiment_id": run.info.experiment_id, "run_id": run.info.run_id,
                "model_sha256": manifest["model_sha256"], "promotion": False}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(record(args.database, json.loads(args.manifest.read_bytes()))))


if __name__ == "__main__":
    main()
