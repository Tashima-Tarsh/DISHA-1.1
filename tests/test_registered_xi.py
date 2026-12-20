from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi import HTTPException

from gl_engine import aws_storage as db, match_workflow as flow, teams


def test_dynamo_wire_format_and_user_scoped_query(monkeypatch):
    client = Mock()
    monkeypatch.setattr(db.boto3, "client", lambda *a, **k: client)
    store = db.DynamoDbStore(db.aws_storage_config_from_env())
    nested = {"players": [{"credits": 7.5, "ownership": None, "available": False}], "xi": ["a", "b"]}
    store.save_match_state("m", "u", "DISCOVERED", nested)
    item = client.put_item.call_args.kwargs["Item"]
    assert item["PK"] == {"S": "MATCH#m"}
    client.get_item.return_value = {"Item": item}
    assert store.get_match_state("m", "u")["payload"] == nested
    store.save_team("u", "m", "team", "gl", nested, 88, 123)
    item = client.put_item.call_args.kwargs["Item"]
    client.get_paginator.return_value.paginate.return_value = [{"Items": []}, {"Items": [item]}]
    assert store.list_teams("u", "m")[0]["lineup"] == nested
    args = client.get_paginator.return_value.paginate.call_args.kwargs
    assert "IndexName" not in args
    assert args["ExpressionAttributeValues"] == {":pk": {"S": "USER#u"}, ":sk": {"S": "MATCH#m#TEAM#"}}


def test_confirmed_only_and_persistence(monkeypatch):
    store = Mock()
    state = {}
    store.get_match_state.side_effect = lambda m, u: state.get((m, u))
    def put(m, u, stage, payload, expected_revision=None):
        if expected_revision is not None:
            assert state[m,u]["revision"] == expected_revision
        revision = 1 if expected_revision is None else expected_revision + 1
        state[m,u] = dict(match_id=m, user_sub=u, lifecycle_state=stage, payload=payload, revision=revision)
    store.save_match_state.side_effect = put
    for module in (flow, teams):
        monkeypatch.setattr(module, "get_storage", lambda: store)
    session = SimpleNamespace(user_sub="u")
    flow.register_match(flow.MatchRegisterRequest(match_id="m", competition="test", format="T20",
        match_date="2026-01-01", home_team="A", away_team="B", venue="v"), session)
    players = [dict(id=f"{team}{i}", team=team, name=f"{team}{i}", credits=8,
                    role=("WK", "AR", "BOWL", "BAT")[i % 4], batting_style="RHB",
                    batting_order_projected=i%11+1, projected_points=i+1)
               for team in "AB" for i in range(12)]
    flow.register_player_pool(flow.PlayerPoolRequest(match_id="m", players=players, fantasy_credits=100), session)
    warehouse = Mock()
    monkeypatch.setattr(flow, "get_s3_warehouse", lambda: warehouse)
    pre = flow.pre_match_research("m", session)
    assert flow.PreMatchResearchResponse(**pre).player_pool_size == 24
    toss = flow.TossRecordRequest(match_id="m", toss_winner="C", toss_decision="bat")
    with pytest.raises(HTTPException):
        flow.record_toss(toss, session)
    toss.toss_winner = "A"
    flow.record_toss(toss, session)
    xi = flow.XIConfirmRequest(match_id="m", home_xi=[f"A{i}" for i in range(11)],
                              away_xi=[f"B{i}" for i in range(11)])
    with pytest.raises(HTTPException):
        flow.confirm_xi(xi.model_copy(update={"home_xi": ["A1"]*11}), session)
    flow.confirm_xi(xi, session)
    post = flow.post_toss_recalculation("m", session)
    assert len(flow.PostTossRecalcResponse(**post).player_intelligence) == 22
    gl = flow.gl_optimize("m", flow.GLOptimizeRequest(match_id="m"), session)
    assert sum(gl["composition"].values()) == 11 and gl["total_credits"] == 88
    warehouse.put_optimization.assert_called_once()
    request = teams.OptimizeRequest(match_id="m")
    result = teams.one_best_gl_team(request, session)["lineup"]
    ids = {p["id"] for p in result["players"]}
    assert len(ids) == 11 and ids <= set(xi.home_xi + xi.away_xi)
    assert result["captain"]["id"] != result["vice_captain"]["id"]
    assert {result["captain"]["id"], result["vice_captain"]["id"]} <= ids
    assert result["total_credits"] == 88 and result["projected_points"] > 0
    save = teams.SaveTeamRequest(match_id="m", team_name="one", lineup_payload=result,
                                credits_consumed=88, expected_points=result["projected_points"])
    saved_teams = {}
    store.save_team.side_effect = lambda **kwargs: saved_teams.setdefault(kwargs["team_name"], kwargs) or "team-1"
    saved = teams.save_team(save, session)
    store.get_team.side_effect = lambda **kwargs: {"team_id": kwargs["team_id"], "match_id": kwargs["match_id"],
        **saved_teams["one"], "lineup": saved_teams["one"]["lineup_payload"]}
    retrieved = teams.get_saved_team(saved["team_id"], "m", session)
    assert retrieved["team"]["lineup"] == result
    assert retrieved["team"]["expected_points"] == result["projected_points"]
    selected = [p for p in state["m","u"]["payload"]["players"] if p["id"] in ids]
    original_roles = [p["role"] for p in selected]
    for player in selected:
        player["role"] = "BAT"
    with pytest.raises(HTTPException):
        teams.save_team(save, session)
    for player, role in zip(selected, original_roles):
        player["role"] = role
    forged_roles = result.copy()
    forged_roles["players"] = [dict(p, role="BAT") for p in result["players"]]
    teams.save_team(save.model_copy(update={"lineup_payload": forged_roles}), session)
    invalid_roster = result.copy()
    invalid_roster["players"] = [dict(p, team="A") for p in result["players"]]
    with pytest.raises(HTTPException):
        teams.save_team(save.model_copy(update={"lineup_payload": invalid_roster}), session)
    with pytest.raises(HTTPException):
        teams.save_team(save.model_copy(update={"credits_consumed": result["total_credits"] - 0.1}), session)
    invalid_leaders = result.copy()
    invalid_leaders["vice_captain"] = result["captain"]
    with pytest.raises(HTTPException):
        teams.save_team(save.model_copy(update={"lineup_payload": invalid_leaders}), session)
    for player in selected:
        player["team"] = "A"
    with pytest.raises(HTTPException):
        teams.save_team(save, session)
    for player in selected:
        player["team"] = player["id"][0]
    save.lineup_payload["players"][0]["id"] = "A11"
    with pytest.raises(HTTPException):
        teams.save_team(save, session)
    assert store.save_team.call_count == 2
    state["m","u"]["lifecycle_state"] = "LIVE"
    with pytest.raises(HTTPException):
        teams.one_best_gl_team(request, session)
