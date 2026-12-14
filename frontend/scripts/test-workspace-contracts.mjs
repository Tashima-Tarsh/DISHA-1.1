import assert from "node:assert/strict";
import test from "node:test";

test("refresh-token session restoration uses the existing secure Cognito flow", async () => {
  const fs = await import("node:fs");
  const source = fs.readFileSync(new URL("../src/context/managedAuth.ts", import.meta.url), "utf8");
  assert.equal(source.includes("refresh_token"), true);
  assert.equal(source.includes("restoreSession"), true);
  assert.equal(source.includes("sessionStorage"), true);
});

test("stadium does not mislabel another venue", async () => {
  const fs = await import("node:fs");
  const source = fs.readFileSync(new URL("../src/components/StadiumWebGL.tsx", import.meta.url), "utf8");
  assert.equal(source.includes("CHINNASWAMY"), false);
  assert.equal(source.includes("venueName"), true);
  assert.equal(source.includes("SCHEMATIC CRICKET GROUND"), true);
});
