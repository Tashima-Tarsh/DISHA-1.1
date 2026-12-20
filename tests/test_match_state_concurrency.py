from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from botocore.exceptions import ClientError
from fastapi import HTTPException

from gl_engine import aws_storage as db, match_workflow as flow


def test_match_state_write_requires_expected_revision(monkeypatch):
    client = Mock()
    monkeypatch.setattr(db.boto3, "client", lambda *a, **k: client)
    store = db.DynamoDbStore(db.aws_storage_config_from_env())

    store.save_match_state("m", "u", "DISCOVERED", {"match_id": "m"}, expected_revision=3)

    kwargs = client.put_item.call_args.kwargs
    assert kwargs["ConditionExpression"] == "revision = :expected_revision"
    assert kwargs["ExpressionAttributeValues"][":expected_revision"] == {"N": "3"}
    assert kwargs["Item"]["revision"] == {"N": "4"}


def test_match_state_registration_cannot_overwrite_existing_item(monkeypatch):
    client = Mock()
    monkeypatch.setattr(db.boto3, "client", lambda *a, **k: client)
    store = db.DynamoDbStore(db.aws_storage_config_from_env())

    store.save_match_state("m", "u", "DISCOVERED", {"match_id": "m"})

    kwargs = client.put_item.call_args.kwargs
    assert kwargs["ConditionExpression"] == "attribute_not_exists(PK)"
    assert kwargs["Item"]["revision"] == {"N": "1"}


def test_revision_less_record_upgrades_only_if_still_legacy(monkeypatch):
    client = Mock()
    monkeypatch.setattr(db.boto3, "client", lambda *a, **k: client)
    store = db.DynamoDbStore(db.aws_storage_config_from_env())

    store.save_match_state("m", "u", "DISCOVERED", {"match_id": "m"}, expected_revision=0)

    kwargs = client.put_item.call_args.kwargs
    assert kwargs["ConditionExpression"] == "attribute_not_exists(revision)"
    assert kwargs["Item"]["revision"] == {"N": "1"}


def test_normal_post_registration_update_uses_revision_not_create_condition(monkeypatch):
    store = Mock()
    state = {
        "match_id": "m",
        "user_sub": "u",
        "lifecycle_state": "DISCOVERED",
        "revision": 1,
        "payload": {"match_id": "m", "registered_by": "u", "lifecycle_state": "DISCOVERED"},
    }
    store.get_match_state.return_value = state
    monkeypatch.setattr(flow, "get_storage", lambda: store)

    flow._save_state("m", "u", state, dict(state["payload"], lifecycle_state="PLAYER_POOL_AVAILABLE"))

    store.save_match_state.assert_called_once_with(
        "m", "u", "PLAYER_POOL_AVAILABLE", dict(state["payload"], lifecycle_state="PLAYER_POOL_AVAILABLE"), expected_revision=1,
    )


def test_revision_less_post_registration_update_upgrades_safely(monkeypatch):
    store = Mock()
    state = {
        "match_id": "m",
        "user_sub": "u",
        "lifecycle_state": "DISCOVERED",
        "payload": {"match_id": "m", "registered_by": "u", "lifecycle_state": "DISCOVERED"},
    }
    store.get_match_state.return_value = state
    monkeypatch.setattr(flow, "get_storage", lambda: store)

    flow._save_state("m", "u", state, dict(state["payload"], lifecycle_state="PLAYER_POOL_AVAILABLE"))

    store.save_match_state.assert_called_once_with(
        "m", "u", "PLAYER_POOL_AVAILABLE", dict(state["payload"], lifecycle_state="PLAYER_POOL_AVAILABLE"), expected_revision=0,
    )


def test_revision_conflict_is_distinct_from_storage_outage(monkeypatch):
    client = Mock()
    error = ClientError({"Error": {"Code": "ConditionalCheckFailedException", "Message": "revision changed"}}, "PutItem")
    client.put_item.side_effect = error
    monkeypatch.setattr(db.boto3, "client", lambda *a, **k: client)
    store = db.DynamoDbStore(db.aws_storage_config_from_env())

    with pytest.raises(db.MatchStateConflict):
        store.save_match_state("m", "u", "DISCOVERED", {"match_id": "m"}, expected_revision=1)


def test_actual_registration_then_player_pool_update_obeys_conditions(monkeypatch):
    client = Mock()
    item = None

    def put_item(**kwargs):
        nonlocal item
        condition = kwargs["ConditionExpression"]
        if condition == "attribute_not_exists(PK)":
            assert item is None
        elif condition == "revision = :expected_revision":
            assert item["revision"]["N"] == kwargs["ExpressionAttributeValues"][":expected_revision"]["N"]
        else:
            raise AssertionError(f"Unexpected write condition: {condition}")
        item = kwargs["Item"]
        return {}

    client.put_item.side_effect = put_item
    client.get_item.side_effect = lambda **kwargs: {"Item": item} if item else {}
    monkeypatch.setattr(db.boto3, "client", lambda *a, **k: client)
    store = db.DynamoDbStore(db.aws_storage_config_from_env())
    monkeypatch.setattr(flow, "get_storage", lambda: store)
    session = SimpleNamespace(user_sub="u")

    flow.register_match(flow.MatchRegisterRequest(
        match_id="m", competition="test", format="T20", match_date="2026-01-01",
        home_team="A", away_team="B", venue="v",
    ), session)
    state = store.get_match_state("m", "u")
    flow.register_player_pool(flow.PlayerPoolRequest(
        match_id="m",
        players=[dict(
            id=f"{team}{i}", name=f"{team}{i}", team=team, credits=8,
            role=("WK", "AR", "BOWL", "BAT")[i % 4], batting_style="RHB",
            batting_order_projected=i % 11 + 1,
        ) for team in "AB" for i in range(11)],
        fantasy_credits=100,
    ), session)

    assert client.put_item.call_count == 2
    assert client.put_item.call_args.kwargs["ConditionExpression"] == "revision = :expected_revision"
    assert store.get_match_state("m", "u")["revision"] == 2


def test_confirmed_roster_rejects_mismatched_lifecycle_state():
    state = {
        "match_id": "m",
        "user_sub": "u",
        "lifecycle_state": "XI_CONFIRMED",
        "payload": {"lifecycle_state": "TOSS_RECORDED"},
    }
    with pytest.raises(HTTPException) as exc:
        flow.confirmed_roster(state, "m", "u")
    assert exc.value.status_code == 409


def test_stale_matchup_write_returns_conflict(monkeypatch):
    state = {
        "match_id": "m",
        "user_sub": "u",
        "lifecycle_state": "DISCOVERED",
        "revision": 1,
        "payload": {"match_id": "m", "matchup_data": []},
    }
    store = Mock()
    store.get_match_state.return_value = state
    store.save_match_state.side_effect = db.MatchStateConflict
    monkeypatch.setattr(flow, "get_storage", lambda: store)
    request = flow.MatchupDataRequest(
        match_id="m",
        matchups=[dict(batter="b", bowler="p", balls=6, runs=4, dismissals=0, dots=2, fours=1, sixes=0)],
    )

    with pytest.raises(HTTPException) as exc:
        flow.register_matchup_data(request, SimpleNamespace(user_sub="u"))

    assert exc.value.status_code == 409
    assert exc.value.detail == "Match state changed; reload and retry"
    args, kwargs = store.save_match_state.call_args
    assert args[:3] == ("m", "u", "DISCOVERED")
    assert args[3]["matchup_data"][0]["batter"] == "b"
    assert args[3]["matchup_data_registered_by"] == "u"
    assert kwargs == {"expected_revision": 1}
