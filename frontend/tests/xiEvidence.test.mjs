import test from "node:test";
import assert from "node:assert/strict";
import { sourceReportedFixture, attestSourceFixture } from "../src/components/xiEvidence.ts";

function input() {
  const teams = ["A", "B"].map(team => ({
    team,
    players: Array.from({ length: 11 }, (_, i) => ({ id: `${team}${i}`, name: `${team}${i}`, role: "BAT" })),
  }));
  return { matchId: "provider:123", matchDate: "2026-12-22T13:30:00Z", gender: "male", format: "T20", source: "provider", tossWinner: "A", tossDecision: "bat", fresh: true, teams };
}

test("fresh provider XI remains unattested until a distinct human confirmation", () => {
  const imported = sourceReportedFixture(input());
  assert.equal(imported.readyForReview, true);
  assert.equal(imported.fixture.xi_status, "source_reported_xi");
  assert.equal(imported.fixture.xi_confirmed, false);
  assert.equal(imported.fixture.batting_first_confirmed, false);
  assert.equal(attestSourceFixture(imported.fixture, false).xi_confirmed, false);
  const confirmed = attestSourceFixture(imported.fixture, true);
  assert.equal(confirmed.xi_confirmed, true);
  assert.equal(confirmed.batting_first_confirmed, true);
  assert.equal(confirmed.xi_status, "caller_supplied_xi");
});

test("stale or incomplete provider XI cannot be attested", () => {
  assert.equal(sourceReportedFixture({ ...input(), fresh: false }).readyForReview, false);
  const incomplete = input(); incomplete.teams[0].players.pop();
  assert.equal(sourceReportedFixture(incomplete).readyForReview, false);
});

test("unknown toss winner cannot invent a batting side for bowl", () => {
  assert.equal(sourceReportedFixture({ ...input(), tossWinner: "C", tossDecision: "bowl" }).readyForReview, false);
});
