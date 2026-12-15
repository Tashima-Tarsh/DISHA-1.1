import pytest
from pydantic import ValidationError

from gl_engine.intelligence.pipeline import Fixture


def fixture(**changes):
    players = [{"id": str(i), "name": f"Player {i}"} for i in range(22)]
    value = {"match_id": "m", "match_date": "2026-12-15", "gender": "male", "format": "T20",
             "source": "caller supplied", "xi_confirmed": True, "batting_first_confirmed": True,
             "team_a": players[:11], "team_b": players[11:]}
    value.update(changes)
    return value


def test_existing_named_fixture_contract_is_preserved():
    parsed = Fixture.model_validate(fixture())
    assert len(parsed.team_a) == len(parsed.team_b) == 11
    assert parsed.xi_status is None


def test_canonical_playing_xi_contract_preserves_source_attestation():
    parsed = Fixture.model_validate(fixture(team_a=None, team_b=None, xi_confirmed=False,
        xi_status="caller_supplied_xi", toss={"batting_first": "A"},
        playing_xi={"A": [str(i) for i in range(11)], "B": [str(i) for i in range(11, 22)]}))
    assert parsed.xi_status == "caller_supplied_xi"
    assert parsed.team_a[0].id == "0"
    assert parsed.xi_confirmed is True


def test_playing_xi_rejects_ambiguous_contract_and_missing_toss():
    with pytest.raises(ValidationError):
        Fixture.model_validate(fixture(playing_xi={"A": [str(i) for i in range(11)], "B": [str(i) for i in range(11, 22)]}))
