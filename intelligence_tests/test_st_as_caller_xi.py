import json
from types import SimpleNamespace

import pytest

from scripts.run_st_as_caller_xi import XI, execute


def test_caller_xi_has_eleven_active_plus_designated_fielder_per_side():
    designated = {"Harry Nielsen", "Hugo Burdon"}
    for team, players in XI.items():
        assert len(players) == 12
        assert len({pid for _, pid in players}) == 12
        assert len([name for name, _ in players if name not in designated]) == 11
        assert len([name for name, _ in players if name in designated]) == 1
    assert len({pid for players in XI.values() for _, pid in players}) == 24


def test_caller_xi_missing_hero11_player_fails_before_simulation(tmp_path):
    path = tmp_path / "hero.json"
    path.write_text(json.dumps({"players": []}))
    args = SimpleNamespace(hero11=str(path))
    with pytest.raises(ValueError, match="37-player"):
        execute(args)
