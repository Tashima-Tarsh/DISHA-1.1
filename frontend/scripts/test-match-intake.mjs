import assert from "node:assert/strict";
import test from "node:test";
import { checkedLineup, confirmedPlayers, saveRegisteredTeam } from "../src/registeredTeam.ts";

const ids = Array.from({length:22}, (_, i) => String(i));
const state = {match_id:"x", lifecycle_state:"XI_CONFIRMED", toss:{winner:"A",decision:"bat"},
  confirmed_xi:{home:ids.slice(0,11),away:ids.slice(11)}};
const players = ids.slice(0,11).map(id => ({id, name:`Player ${id}`, team:Number(id)<11?"A":"B"}));
const lineup = {match_id:"x",players,captain:players[0],vice_captain:players[1],total_credits:88,projected_points:123};
test("require the selected match, a toss and two unique XIs", () => {
  assert.equal(confirmedPlayers("x",state).size,22);
  assert.throws(() => confirmedPlayers("y",state));
  assert.throws(() => confirmedPlayers("x",{...state,toss:null}));
  assert.throws(() => confirmedPlayers("x",{...state,lifecycle_state:"TOSS_RECORDED"}));
  assert.throws(() => confirmedPlayers("x",{...state,confirmed_xi:{home:ids.slice(0,11),away:ids.slice(10,21)}}));
});
test("only display 11 eligible players with distinct leadership", () => {
  const check = overrides => checkedLineup("x",new Set(ids),{match_id:"x",lineup:{...lineup,...overrides}});
  assert.equal(check({}).players.length,11);
  assert.throws(() => check({match_id:"y"}));
  assert.throws(() => check({captain:players[1]}));
  assert.throws(() => check({captain:{id:"21"}}));
  assert.throws(() => check({players:[...players.slice(0,10),players[0]]}));
  assert.throws(() => check({players:[...players.slice(0,10),{id:"bench"}]}));
  assert.throws(() => check({total_credits:null}));
  assert.throws(() => check({projected_points:null}));
});

test("save then retrieve the generated team without inventing persistence", async () => {
  const requests = [];
  globalThis.fetch = async (url, options={}) => {
    requests.push({url, options});
    if (url === "/api/v1/lineup/teams/save") {
      const body = JSON.parse(options.body);
      assert.equal(body.credits_consumed,88);
      assert.equal(body.expected_points,123);
      assert.deepEqual(body.lineup_payload,lineup);
      return new Response(JSON.stringify({status:"saved",match_id:"x",team_id:"team-1"}));
    }
    assert.equal(url,"/api/v1/lineup/teams/saved/team-1?match_id=x");
    assert.equal(options.headers.Authorization,"Bearer token");
    return new Response(JSON.stringify({team:{team_id:"team-1",match_id:"x",lineup}}));
  };
  assert.equal(await saveRegisteredTeam("x",lineup,"token"),"team-1");
  assert.equal(requests.length,2);
});

test("reject a retrieval mismatch and never claim success", async () => {
  globalThis.fetch = async url => new Response(JSON.stringify(url.endsWith("teams/save")
    ? {status:"saved",match_id:"x",team_id:"team-1"}
    : {team:{team_id:"team-1",match_id:"x",lineup:{...lineup,total_credits:0}}}));
  await assert.rejects(() => saveRegisteredTeam("x",lineup,"token"), /does not match/);
  globalThis.fetch = async url => new Response(JSON.stringify(url.endsWith("teams/save")
    ? {status:"saved",match_id:"x",team_id:"team-1"}
    : {team:{team_id:"team-1",match_id:"x",lineup:{...lineup,players:lineup.players.map((p,i) => i ? p : {...p,team:"B"})}}}));
  await assert.rejects(() => saveRegisteredTeam("x",lineup,"token"), /does not match/);
});
