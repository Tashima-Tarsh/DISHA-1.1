from pathlib import Path


def test_unified_runtime_contains_existing_provider_dependencies_and_import_gate():
    root = Path(__file__).resolve().parents[1]
    requirements = (root / "infra/aws/runtime-requirements.txt").read_text().splitlines()
    assert "cricdata==0.3.2" in requirements
    assert "pycricbuzz==2.4" in requirements
    build = (root / "infra/aws/build_runtime.sh").read_text()
    assert "ESPNCricinfoClient().client is not None" in build
    assert "CricbuzzClient().client is not None" in build
