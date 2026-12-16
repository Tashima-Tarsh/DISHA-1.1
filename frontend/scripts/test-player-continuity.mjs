import assert from "node:assert/strict";
import test from "node:test";
import { decodePool, encodePool, importPool } from "../src/components/playerPool.ts";

test("imported players retain canonical identity, roles and saved credits", () => {
  const rows = importPool("name,team,role,credits,ownership,captain_pct\nPlayer One,Alpha,BAT,9.5,42,3\nPlayer Two,Beta,BOWL,8,17,1", "Alpha", "Beta");
  assert.equal(rows.length, 2);
  const roundTrip = decodePool(encodePool(rows));
  assert.equal(roundTrip[0].credits, "9.5");
  assert.equal(roundTrip[1].credits, "8");
  assert.equal(roundTrip[0].side, "A");
  assert.equal(roundTrip[1].side, "B");
});

test("54 imported players are not silently dropped", () => {
  const text = "name,team,role,credits\n" + Array.from({ length: 54 }, (_, i) => `Player ${i},Alpha,BAT,${7 + i % 4}`).join("\n");
  const rows = importPool(text, "Alpha", "Beta");
  assert.equal(rows.length, 54);
  assert.equal(rows.filter(row => row.credits !== "").length, 54);
});

test("pool identity and credits survive saved text representation", () => {
  const rows = Array.from({ length: 22 }, (_, i) => ({ id: `p${i}`, name: `Player ${i}`, side: i < 11 ? "A" : "B", role: "BAT", credits: "8.5", ownership: "25", captain: "2", vice: "1", positions: "", lastMatch: "yes" }));
  const decoded = decodePool(encodePool(rows));
  assert.equal(decoded.length, 22);
  assert.equal(decoded.every(row => row.credits === "8.5" && row.id.startsWith("p")), true);
});
