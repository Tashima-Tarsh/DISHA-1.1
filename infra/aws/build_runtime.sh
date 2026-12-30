#!/usr/bin/env bash
set -euo pipefail
: "${SOURCE_REVISION:?Exact accepted Git revision required}"
: "${ARTIFACT_BUCKET:=disha-cricket-evidence-foundation-archive-wcey2ak5ftu1}"
: "${ARTIFACT_KEY:=runtime/v1/${SOURCE_REVISION}/function.zip}"
export ARTIFACT_KEY
ROOT=/tmp/cricket-source
PKG=/tmp/package
rm -rf "$ROOT" "$PKG"
mkdir -p "$ROOT" "$PKG/gl_engine" "$PKG/training"
git -C "$ROOT" init -q
git -C "$ROOT" remote add origin https://github.com/Tashima-Tarsh/DISHA-1.1.git
# PR merge commits are already present in the CI checkout. Fetch that exact
# object locally when available rather than depending on remote SHA reachability.
if [[ "$(git rev-parse HEAD 2>/dev/null || true)" == "$SOURCE_REVISION" ]]; then
    git -C "$ROOT" fetch -q --depth=1 "$(git rev-parse --show-toplevel)" "$SOURCE_REVISION"
else
    git -C "$ROOT" fetch -q --depth=1 origin "$SOURCE_REVISION"
fi
git -C "$ROOT" checkout -q --detach FETCH_HEAD
test "$(git -C "$ROOT" rev-parse HEAD)" = "$SOURCE_REVISION"
cp -r "$ROOT/gl_engine/intelligence" "$PKG/gl_engine/"
cp -r "$ROOT/gl_engine/data" "$PKG/gl_engine/"
test -f "$PKG/gl_engine/data/calibrated_phase_priors.json"
test -f "$PKG/gl_engine/data/duplication_model_v3.json"
test -f "$PKG/gl_engine/data/rank1_ev_calibrator_v4.json"
test -f "$PKG/gl_engine/data/hero11_field_duplication.json"
test -f "$PKG/gl_engine/data/hero11_full_opponent_rank.json"
test -f "$PKG/gl_engine/intelligence/hero11_history_v2.json"
mkdir -p "$PKG/scripts"
cp "$ROOT/scripts/run_chronological_full_match_pilot.py" "$ROOT/scripts/run_bbl_nested_retrospective.py" "$ROOT/scripts/evaluate_bbl_fantasy_shrinkage.py" "$ROOT/scripts/audit_bbl_joint_backtest.py" "$PKG/scripts/"
touch "$PKG/scripts/__init__.py"
test -f "$PKG/gl_engine/intelligence/match_ledger.py"
cp -r "$ROOT/gl_engine/providers" "$PKG/gl_engine/"
cp "$ROOT/data/cricsheet/register/people.csv" "$PKG/people.csv"
cp "$ROOT/gl_engine/ownership_status.py" "$ROOT/gl_engine/platform_scoring.py" "$PKG/gl_engine/"
cp "$ROOT/gl_engine/ball_simulator.py" "$ROOT/gl_engine/official_scoring.py" "$ROOT/gl_engine/evidence_scoring.py" "$ROOT/gl_engine/historical_replay.py" "$ROOT/gl_engine/format_rules.py" "$ROOT/gl_engine/complete_events.py" "$PKG/gl_engine/"
cp "$ROOT/training/delivery_features.py" "$PKG/training/"
printf '\n' > "$PKG/gl_engine/__init__.py"
printf '\n' > "$PKG/training/__init__.py"
cp "$ROOT/infra/aws/research_runtime_handler.py" "$PKG/index.py"
cp "$ROOT/infra/aws/simulation_worker_handler.py" "$PKG/simulation_worker_handler.py"
cp "$ROOT/infra/aws/fixture_poll_handler.py" "$PKG/fixture_poll_handler.py"
# The reviewed CloudFormation template is the single source of the immutable index binding.
# Code-only main CI does not need permission to update Lambda environment or IAM.
python - "$ROOT/infra/aws/model-research-runtime.json" "$PKG/evidence_index_binding.json" <<'PYBIND'
import json, pathlib, re, sys
variables = json.loads(pathlib.Path(sys.argv[1]).read_text())["Resources"]["Handler"]["Properties"]["Environment"]["Variables"]
prefix = variables["FAISS_EVIDENCE_PREFIX"]
assert re.fullmatch(r"rag/v1/bbl-players/[0-9a-f]{64}", prefix)
pathlib.Path(sys.argv[2]).write_text(json.dumps({"prefix": prefix, "document_count": 540}))
PYBIND
printf '{"source_revision":"%s"}\n' "$SOURCE_REVISION" > "$PKG/source_revision.json"
cat > "$PKG/release_environment.json" <<'EOF'
{
  "EXPANDED_RAG_BUCKET": "disha-cricket-evidence-foundation-archive-wcey2ak5ftu1",
  "EXPANDED_RAG_PREFIX": "gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/rag-query/",
  "SPECIALIST_BUCKET": "disha11-cricket-data-prod",
  "SPECIALIST_PREFIX": "gl_research/runs/retraining/retrain-20261223-a975f3d-aws-full-v1/candidate-worker/"
}
EOF
cat > "$PKG/simulation_release_environment.json" <<EOF
{
  "SIMULATION_QUEUE_URL": "https://sqs.ap-southeast-2.amazonaws.com/602322433189/disha-simulation-jobs.fifo",
  "SIMULATION_CODE_REVISION": "${SOURCE_REVISION}"
}
EOF
# Python 3.11 Lambda is x86_64 Amazon Linux 2 (glibc 2.26), not the
# Ubuntu CI runner. Resolve wheels for manylinux2014 to enforce compatibility.
python -m pip install --disable-pip-version-check --only-binary=:all: --no-compile \
    --platform manylinux2014_x86_64 --implementation cp --python-version 3.11 --abi cp311 \
    --target "$PKG" -r "$ROOT/infra/aws/runtime-requirements.txt"
python -m compileall -q "$PKG/index.py" "$PKG/gl_engine" "$PKG/training"
# Only remove known build/test files. Runtime package data (including compressed
# Botocore service models, SciPy NPZ assets, and application data) is not disposable.
find "$PKG" -type d \( -name __pycache__ -o -name tests \) -prune -exec rm -rf {} +
# FAISS loader falls back to the portable baseline if the AVX modules are absent.
find "$PKG/faiss" -maxdepth 1 -type f \( -name '*avx2*' -o -name '*avx512*' \) -delete
find "$PKG" -type f \( -name '*.pyc' -o -name '*.pyi' -o -name '*.pyx' -o -name '*.pxd' -o -name '*.pxi' \) -delete
# Preserve SDK-wide endpoint, retry, partition and certificate files, and the
# complete service-model data for every service used by the packaged code or
# AWS credential chain. The release client is installed separately in CI.
find "$PKG/botocore/data" -mindepth 1 -maxdepth 1 -type d \
    ! -name s3 ! -name sqs ! -name bedrock-runtime ! -name sns ! -name sts ! -name sso ! -name sso-oidc \
    -exec rm -rf {} +
# Deployment does not compile native extensions. Keep distribution metadata.
find "$PKG" -type d \( -name include -o -name headers \) -prune -exec rm -rf {} +
find "$PKG" -type f \( -name '*.so' -o -name '*.so.*' \) -exec strip --strip-unneeded {} +
du -h -d 1 "$PKG" | sort -h
export DATA_BUCKET=disha-cricket-evidence-foundation-archive-wcey2ak5ftu1
export ARCHIVE_SHA=10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0
export SIMULATION_CODE_REVISION="$SOURCE_REVISION"
export MALE_MODEL_PREFIX=models/v1/10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0/b9e953770c5a278774762bbea905b361d6126111/disha-cricket-model-training-55032427-d6ab-4a27-965f-ae7d8a3d108c/male
export FEMALE_MODEL_PREFIX=models/v1/10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0/162153f737cfeecf10dc80601caa6e06a63ec2b9/disha-cricket-model-training-31dc3a83-ef20-4810-b9e9-1e980ef3b9e0/female
# Probe the pruned tree itself, without site-packages masking missing dependencies
# or imports regenerating bytecode. Client construction is local, not an AWS call.
(
    cd "$PKG"
    AWS_EC2_METADATA_DISABLED=true AWS_DEFAULT_REGION="${AWS_DEFAULT_REGION:-${AWS_REGION:-ap-southeast-2}}" \
        PYTHONPATH="$PKG" python -B -S - <<'PY'
from pathlib import Path
import json

import boto3
import faiss
import numpy as np
from scipy.stats import qmc

from index import handler, evidence_prefix
from simulation_worker_handler import handler as simulation_handler
from fixture_poll_handler import handler as poll_handler
from gl_engine.ownership_status import ownership_estimation_status
from gl_engine.platform_scoring import profile
from gl_engine.intelligence.drift_monitor import handler as drift_handler
from gl_engine.intelligence.faiss_rag import FaissEvidenceStore
from gl_engine.providers import ESPNCricinfoClient, CricbuzzClient
from gl_engine.intelligence.t20_bayes_quantum import artifact
from gl_engine.intelligence.player_styles import get_player_style, load_player_styles
import gl_engine.intelligence as intelligence

assert callable(handler) and callable(poll_handler) and callable(simulation_handler)
assert evidence_prefix() == json.loads(Path("evidence_index_binding.json").read_text())["prefix"]
assert ownership_estimation_status()["actual_ownership_calibrated"] is False
assert ownership_estimation_status()["historical_model_active"] is True
assert ownership_estimation_status()["full_opponent_rank_calibration"]["clean_rows"] > 4_000_000
assert profile("Dream11")["rule_version"]
hero11 = profile("HERO11")
assert hero11["status"] == "USER_CONFIGURED_DREAM11_INSTANCE"
assert hero11["captain_multiplier"] == 2.0
assert hero11["vice_captain_multiplier"] == 1.5
assert ESPNCricinfoClient().client is not None
assert CricbuzzClient().client is not None
assert artifact()["research_only"] is True
assert Path(intelligence.__file__).with_name("observed_phase_prior.json").is_file()
# Confirm the production package contains and loads the same registry as the source.
assert len(load_player_styles()) >= 180
assert get_player_style("MS Dhoni")["batting_hand"] == "R"
assert get_player_style("Zzz Nonexistent Playername")["batting_hand"] is None

for service, operation in {
    "s3": "GetObject",
    "sqs": "SendMessage",
    "sns": "Publish",
    "sts": "AssumeRole",
    "sso": "GetRoleCredentials",
    "sso-oidc": "CreateToken",
    "bedrock-runtime": "InvokeModel",
}.items():
    client = boto3.client(service)
    assert operation in client.meta.service_model.operation_names, service

# Exercise the portable FAISS shared library and preserve SciPy's Sobol data.
vectors = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float32)
index = faiss.IndexIDMap2(faiss.IndexFlatIP(2))
index.add_with_ids(vectors, np.array([540, 123], dtype=np.int64))
restored = faiss.deserialize_index(faiss.serialize_index(index))
distances, ids = restored.search(vectors, 1)
assert ids[:, 0].tolist() == [540, 123]
assert np.allclose(distances[:, 0], 1.0)
assert qmc.Sobol(2, scramble=False).random_base2(1).shape == (2, 2)
print("RUNTIME_IMPORT_AND_NATIVE_SMOKE_OK")
PY
)
python - <<'PY'
import hashlib,json,os,pathlib,zipfile
root=pathlib.Path('/tmp/package')
size=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
print(f"UNCOMPRESSED_BYTES={size} (limit=262144000)", flush=True)
assert size < 262144000, size
out=pathlib.Path('/tmp/function.zip')
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
    for path in root.rglob('*'):
        if path.is_file(): archive.write(path,path.relative_to(root).as_posix())
record={'source_revision':os.environ['SOURCE_REVISION'],'artifact_key':os.environ['ARTIFACT_KEY'],
        'artifact_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'uncompressed_bytes':size,
        'runtime':'python3.11','dependency_manifest':'infra/aws/runtime-requirements.txt',
        'dependency_manifest_sha256':hashlib.sha256(pathlib.Path('/tmp/cricket-source/infra/aws/runtime-requirements.txt').read_bytes()).hexdigest(),
        'source_revision_file':'source_revision.json',
        'rollback':'Previous Lambda code configuration retained by deployment ledger'}
pathlib.Path('/tmp/build-provenance.json').write_text(json.dumps(record,indent=2))
PY
# A pull request may build and validate the identical package, never publish it.
if [[ "${BUILD_ONLY:-0}" == 1 ]]; then
    echo "Runtime package verified; upload skipped (BUILD_ONLY=1)"
    exit 0
fi
aws s3 cp /tmp/function.zip "s3://${ARTIFACT_BUCKET}/${ARTIFACT_KEY}" --only-show-errors
aws s3 cp /tmp/build-provenance.json "s3://${ARTIFACT_BUCKET}/runtime/v1/${SOURCE_REVISION}/provenance.json" --only-show-errors
aws s3 cp "$PKG/simulation_release_environment.json" "s3://${ARTIFACT_BUCKET}/runtime/v1/${SOURCE_REVISION}/simulation-environment.json" --only-show-errors
