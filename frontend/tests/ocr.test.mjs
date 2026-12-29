import test from "node:test";
import assert from "node:assert/strict";
import {suggestions} from "../src/saas/heroRows.ts";

test("Hero11 player list splits percentages from names and puts points before credits",()=>{
  const raw = "%seioy Points Credits\nD D Warner\n\n88.62% 308 9\nTHU Played last match\nD ATurner\n16.77% 131 8 |";
  const players = [{name:"David Warner"},{name:"Ashton Turner"}];
  assert.deepEqual(suggestions(raw,players,"auto"),[[0,{ownership:88.62,credits:9}],[1,{ownership:16.77,credits:8}]]);
  assert.deepEqual(suggestions("Points Credits\nD Warner\n88% 31",players,"auto"),[[0,{ownership:88}]]);
});
test("No ambiguous or duplicated name, unlabeled captain pair, or invalid percentage",()=>{
  const rows = [{name:"Adam Turner"},{name:"Ashton Turner"}];
  for(const s of ["A Turner C 5%", "Adam Turner 3% 5%", "Adam Turner C 120%", "Adam Turner C 4%\nAdam Turner C 8%"])
    assert.deepEqual(suggestions(s,rows,"auto"),[]);
  assert.deepEqual(suggestions("Ashton Turner 2.2% 3.1%",rows,"pair"),[[1,{captain_ownership:2.2,vice_ownership:3.1}]]);
});
