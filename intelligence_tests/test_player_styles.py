"""Player handedness backend: lookup by name, unknown stays unknown."""
from gl_engine.intelligence.player_styles import apply_styles, get_player_style, load_player_styles


def test_registry_loaded_with_provenance():
    styles = load_player_styles()
    assert len(styles) >= 180
    dhoni = styles.get("MS Dhoni") or {}
    # at least known internationals from Wikipedia infobox source
    assert any(s["batting_hand"] for s in styles.values())
    assert all(s["source"] for s in styles.values())


def test_known_and_unknown_players():
    known = get_player_style("MS Dhoni")
    assert known["batting_hand"] == "R"
    unknown = get_player_style("Zzz Nonexistent Playername")
    assert unknown["batting_hand"] is None and unknown["bowling_style"] is None
    assert unknown["source"] == "unknown_not_in_registry"


def test_apply_styles_only_known_keys():
    lineup = [{"id": "MS Dhoni", "name": "MS Dhoni"}, {"id": "x1", "name": "Zzz Nonexistent Playername"}]
    apply_styles(lineup)
    assert lineup[0].get("batting_hand") == "R"
    assert "batting_hand" not in lineup[1] and "bowling_style" not in lineup[1]  # never invented
