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
git -C "$ROOT" fetch -q --depth=1 origin "$SOURCE_REVISION"
git -C "$ROOT" checkout -q --detach FETCH_HEAD
test "$(git -C "$ROOT" rev-parse HEAD)" = "$SOURCE_REVISION"
cp -r "$ROOT/gl_engine/intelligence" "$PKG/gl_engine/"
mkdir -p "$PKG/scripts"
cp "$ROOT/scripts/run_chronological_full_match_pilot.py" "$ROOT/scripts/run_bbl_nested_retrospective.py" "$ROOT/scripts/evaluate_bbl_fantasy_shrinkage.py" "$ROOT/scripts/audit_bbl_joint_backtest.py" "$PKG/scripts/"
touch "$PKG/scripts/__init__.py"
test -f "$PKG/gl_engine/intelligence/match_ledger.py"
cp -r "$ROOT/gl_engine/providers" "$PKG/gl_engine/"
cp "$ROOT/gl_engine/ownership_status.py" "$PKG/gl_engine/"
cp "$ROOT/gl_engine/ball_simulator.py" "$ROOT/gl_engine/official_scoring.py" "$ROOT/gl_engine/evidence_scoring.py" "$ROOT/gl_engine/historical_replay.py" "$ROOT/gl_engine/format_rules.py" "$ROOT/gl_engine/complete_events.py" "$PKG/gl_engine/"
cp "$ROOT/training/delivery_features.py" "$PKG/training/"
printf '\n' > "$PKG/gl_engine/__init__.py"
printf '\n' > "$PKG/training/__init__.py"
cp "$ROOT/infra/aws/research_runtime_handler.py" "$PKG/index.py"
cp "$ROOT/infra/aws/fixture_poll_handler.py" "$PKG/fixture_poll_handler.py"
printf '{"source_revision":"%s"}\n' "$SOURCE_REVISION" > "$PKG/source_revision.json"
python -m pip install --disable-pip-version-check --only-binary=:all: --target "$PKG" -r "$ROOT/infra/aws/runtime-requirements.txt"
python -m compileall -q "$PKG/index.py" "$PKG/gl_engine" "$PKG/training"
# FAISS loader falls back to its baseline module when optimized CPU variants are
# absent. Remove only optional AVX modules and third-party test/development data
# to remain below Lambda's 250 MB uncompressed package limit.
find "$PKG" -type d \( -name __pycache__ -o -name tests -o -name testing \) -prune -exec rm -rf {} +
find "$PKG/faiss" -maxdepth 1 -type f \( -name '*avx2*' -o -name '*avx512*' -o -name '*avx512_spr*' \) -delete
find "$PKG" -type f \( -name '*.pyc' -o -name '*.dist-info' -o -name '*.egg-info' \) -delete
find "$PKG" -type f \( -name '*.pyx' -o -name '*.pxd' -o -name '*.pxi' -o -name '*.dat' -o -name '*.npz' -o -name '*.csv' -o -name '*.gz' \) -delete
# Deployment does not run package managers or compile native extensions.
rm -rf "$PKG/pip" "$PKG/setuptools" "$PKG/wheel" "$PKG/pkg_resources"
find "$PKG" -type d \( -name include -o -name headers \) -prune -exec rm -rf {} +
find "$PKG" -type f -name '*.so' -exec strip --strip-unneeded {} +
du -h -d 1 "$PKG" | sort -h
export DATA_BUCKET=disha-cricket-evidence-foundation-archive-wcey2ak5ftu1
export ARCHIVE_SHA=10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0
export MALE_MODEL_PREFIX=models/v1/10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0/b9e953770c5a278774762bbea905b361d6126111/disha-cricket-model-training-55032427-d6ab-4a27-965f-ae7d8a3d108c/male
export FEMALE_MODEL_PREFIX=models/v1/10359339291d8d627b73e69799a85f15b5ddb49d0629ca0b29c7deb139230ec0/162153f737cfeecf10dc80601caa6e06a63ec2b9/disha-cricket-model-training-31dc3a83-ef20-4810-b9e9-1e980ef3b9e0/female
PYTHONPATH="$PKG" python -c 'from index import handler; assert callable(handler); from gl_engine.ownership_status import ownership_estimation_status; assert ownership_estimation_status()["actual_ownership_calibrated"] is False; from gl_engine.intelligence.faiss_rag import FaissEvidenceStore; from gl_engine.providers import ESPNCricinfoClient,CricbuzzClient; assert ESPNCricinfoClient().client is not None; assert CricbuzzClient().client is not None; from gl_engine.intelligence.t20_bayes_quantum import artifact; assert artifact()["research_only"] is True; from pathlib import Path; import gl_engine.intelligence as intelligence; assert Path(intelligence.__file__).with_name("observed_phase_prior.json").is_file()'
python - <<'PY'
import hashlib,json,os,pathlib,zipfile
root=pathlib.Path('/tmp/package')
size=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())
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
aws s3 cp /tmp/function.zip "s3://${ARTIFACT_BUCKET}/${ARTIFACT_KEY}" --only-show-errors
aws s3 cp /tmp/build-provenance.json "s3://${ARTIFACT_BUCKET}/runtime/v1/${SOURCE_REVISION}/provenance.json" --only-show-errors
