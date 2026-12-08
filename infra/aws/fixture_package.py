"""Reproducible buildspec for the pinned model + fixture Lambda package."""
import json


def buildspec(source_revision: str) -> str:
    commands = [
        "mkdir -p /tmp/cricket-source /tmp/package/gl_engine /tmp/package/infra",
        "git -C /tmp/cricket-source init -q",
        "git -C /tmp/cricket-source remote add origin https://github.com/Tashima-Tarsh/DISHA-1.1.git",
        f"git -C /tmp/cricket-source fetch -q --depth=1 origin {source_revision}",
        "git -C /tmp/cricket-source checkout -q --detach FETCH_HEAD",
        f'test "$(git -C /tmp/cricket-source rev-parse HEAD)" = "{source_revision}"',
        "cp -r /tmp/cricket-source/gl_engine /tmp/package/",
        "cp /tmp/cricket-source/infra/aws/research_runtime_handler.py /tmp/package/index.py",
        "cp /tmp/cricket-source/infra/aws/fixture_poll_handler.py /tmp/package/fixture_poll_handler.py",
        "python -m pip install --disable-pip-version-check --only-binary=:all: --target /tmp/package numpy==1.26.4 scipy==1.13.1 scikit-learn==1.5.2 pydantic==2.10.6 cricdata==0.3.2 pycricbuzz==2.4 boto3",
        "python -m compileall -q /tmp/package/index.py /tmp/package/gl_engine /tmp/package/fixture_poll_handler.py",
        "find /tmp/package -type d \\( -name tests -o -name __pycache__ \\) -prune -exec rm -rf {} +",
        "find /tmp/package -type f -name '*.pyc' -delete",
        "PYTHONPATH=/tmp/package python -c 'from index import handler; from fixture_poll_handler import handler as poll; from gl_engine.providers import ESPNCricinfoClient,CricbuzzClient; print(\"RUNTIME_IMPORT_OK\")'",
        "cd /tmp/package && python - <<'PY'\nimport pathlib,zipfile\nroot=pathlib.Path('/tmp/package'); files=[p for p in root.rglob('*') if p.is_file()]; size=sum(p.stat().st_size for p in files); print('UNCOMPRESSED_BYTES',size); assert size<250*1024*1024, 'Lambda package exceeds uncompressed limit'\nwith zipfile.ZipFile('/tmp/function.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:\n    for p in files:z.write(p,p.relative_to(root).as_posix())\nprint('PACKAGE_BYTES',pathlib.Path('/tmp/function.zip').stat().st_size)\nPY",
        f"aws s3 cp /tmp/function.zip s3://disha-cricket-evidence-foundation-archive-wcey2ak5ftu1/runtime/v1/{source_revision}/function.zip --only-show-errors",
    ]
    return json.dumps({"version": "0.2", "env": {"shell": "bash"}, "phases": {"build": {"commands": commands}}})
