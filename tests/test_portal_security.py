"""Legacy stored-HTML UI must not be revived; JSON script scalars stay safe."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_legacy_html_portal_is_retired():
    from fastapi import HTTPException
    import pytest
    from gl_engine.routes.portal import live_portal

    with pytest.raises(HTTPException) as error:
        live_portal()
    assert error.value.status_code == 410
    assert not (ROOT / "gl_engine/templates/live_portal.html").exists()


def test_injector_serializes_hostile_player_names_as_javascript_data():
    from gl_engine.routes.portal import build_injector_script

    names = ['<img src=x onerror=alert(1)>', '</script><script>alert(1)</script>', 'quote" \\ \n \u2028 \u2029']
    script = build_injector_script(names, names[0], names[2])
    assert "<img" not in script
    assert "</script" not in script.lower()
    assert "\\u2028" in script and "\\u2029" in script
    for value in names:
        assert json.dumps(value).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026") in script
    assert "automatic contest entry" not in script
