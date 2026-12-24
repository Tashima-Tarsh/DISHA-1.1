import test from "node:test";
import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";

const source = await readFile(new URL("../src/saas/Lineups.tsx", import.meta.url), "utf8");

test("GL contest controls preserve objective and unknown ownership", () => {
  assert.match(source, /payload\.objective = objective/);
  assert.match(source, /payload\.allow_missing_ownership = allowMissingOwnership/);
  assert.match(source, /payload\.contest_simulation = \{ spots, seed, allow_missing_ownership: allowMissingOwnership \}/);
  assert.match(source, /value="top_003_percent"/);
  assert.match(source, /UNKNOWN|unknown/);
});

test("non-joint lineup requests do not inherit joint controls", () => {
  assert.match(source, /if \(mode === "GL_JOINT"\)/);
  assert.doesNotMatch(source, /ownership_weight: ownershipWeight/);
});
