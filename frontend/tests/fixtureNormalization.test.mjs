import test from "node:test";
import assert from "node:assert/strict";
import { teamsFromDetail } from "../src/saas/fixtureNormalization.ts";

test("playing XI ignores squad, bench, reserves and alternate-format keys",()=>{
  const detail={playing_xi:{
    SQUAD:[{id:"s1",name:"Reserve"}],
    T20:[{id:"t1",name:"Wrong format"}],
    Alpha:[{id:"a1",name:"Playing A",canonical_id:"alpha",role:"ALL"}],
    Bravo:[{id:"b1",name:"Playing B",canonical_id:"bravo",role:"BAT"}],
  }};
  const teams=teamsFromDetail(detail);
  assert.equal(teams.length,2);
  assert.deepEqual(teams.map(t=>t.team),["Alpha","Bravo"]);
  assert.equal(teams[0].players[0].canonical_id,"alpha");
  assert.equal(teams[0].players[0].role,"AR");
  assert.equal(teams.some(t=>t.players.some(p=>["s1","t1"].includes(p.id))),false);
});

test("teamPlayers preserves provider canonical identity and role",()=>{
  const detail={playing_xi:{teamPlayers:[
    {type:"SQUAD",team:{name:"Alpha"},players:[{player:{id:"s",name:"Reserve"}}]},
    {type:"PLAYING",team:{longName:"Alpha"},players:[{player:{id:"a",longName:"Playing A",canonical_id:"alpha",role:"BAT"}}]},
  ]}};
  const teams=teamsFromDetail(detail);
  assert.equal(teams.length,1);
  assert.equal(teams[0].players[0].canonical_id,"alpha");
  assert.equal(teams[0].players[0].role,"BAT");
});

test("missing playing XI returns no fabricated roster",()=>{
  assert.deepEqual(teamsFromDetail({playing_xi:null}),[]);
  assert.deepEqual(teamsFromDetail({}),[]);
});
