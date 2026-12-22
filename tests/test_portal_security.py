"""Stored names and scenario data must not become executable portal markup."""
from pathlib import Path


PORTAL = Path(__file__).resolve().parents[1] / "gl_engine/templates/live_portal.html"


def test_legacy_roster_renderer_uses_text_for_untrusted_fields():
    source = PORTAL.read_text()
    start = source.index("function renderRosterTable")
    end = source.index("function", start + 30) if "function" in source[start + 30:] else len(source)
    renderer = source[start:end]
    assert "textContent" in renderer
    for expression in ["${p.name}", "${p.team}", "${p.role}", "${p.style}"]:
        assert expression not in renderer


def test_legacy_solver_renderer_does_not_interpolate_untrusted_names():
    source = PORTAL.read_text()
    start = source.index("function renderSolvedLineup")
    end = source.index("function copyInjectorScriptRaw", start)
    renderer = source[start:end]
    assert "textContent" in renderer
    for expression in ["${p.name}", "${p.team}", "${data.captain}", "${data.vice_captain}"]:
        assert expression not in renderer


def test_injector_serializes_all_player_supplied_javascript_scalars():
    source = (PORTAL.parent.parent / "routes/portal.py").read_text()
    assert 'const captain = {json.dumps(cap_player["name"] if cap_player else "")}' in source
    assert 'const viceCaptain = {json.dumps(vc_player["name"] if vc_player else "")}' in source
    assert 'const captain = "{cap_player' not in source
    assert 'const viceCaptain = "{vc_player' not in source


def test_legacy_portal_does_not_claim_mathematically_proven_rank_one():
    assert "MATHEMATICALLY PROVED SOLO RANK 1" not in PORTAL.read_text()
