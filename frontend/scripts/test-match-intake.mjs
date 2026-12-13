import assert from "node:assert/strict";
import test from "node:test";
import { checkedLineup, confirmedPlayers } from "../src/registeredTeam.ts";

const ids = Array.from({length:22}, (_, i) => String(i));
const state = {match_id:"x", lifecycle_state:"XI_CONFIRMED", toss:{winner:"A",decision:"bat"},
  confirmed_xi:{home:ids.slice(0,11),away:ids.slice(11)}};
const players = ids.slice(0,11).map(id => ({id}));
const lineup = {match_id:"x",players,captain:players[0],vice_captain:players[1]};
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
});
