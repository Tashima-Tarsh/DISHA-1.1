import ast
from pathlib import Path


def test_lightweight_provider_transport_does_not_import_web_runtime():
    tree = ast.parse(Path("gl_engine/providers/transport.py").read_text())
    assert not [node for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                and node.module in {"canonical_provider", "provenance"}]
    from gl_engine.providers.transport import BaseCanonicalAdapter
    assert BaseCanonicalAdapter is not None


def test_bbl_replay_requires_explicit_raw_archive_binding():
    source = Path("infra/aws/research_runtime_handler.py").read_text()
    assert 'os.environ["BBL_RAW_KEY"]' in source
    assert 'os.environ["BBL_MODEL_PREFIX"]' in source
    assert "raw/bbl_male_json.zip" not in source
    assert "model_artifact_prefix=prefix" in source
