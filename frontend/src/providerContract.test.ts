import { discoveryMatches, normalizeDiscoveryMatch } from "./providerContract.js";

export function providerContractChecks() {
  const normalized = normalizeDiscoveryMatch({
    id: "espncricinfo:123", provider: "espncricinfo", provider_id: "123",
    start_utc: "2026-12-17T00:00:00Z", competition: "Example League",
    teams: ["Alpha", "Bravo"], venue: "Ground", format: "T20", status: "UPCOMING",
  });
  if (normalized.fixture_id !== "espncricinfo:123" || normalized.match_date !== "2026-12-17T00:00:00Z") throw new Error("Discovery identity/date mismatch");
  if (normalized.event_name !== "Example League") throw new Error("Competition mapping mismatch");
  if (discoveryMatches({matches: []}).length !== 0) throw new Error("Empty discovery contract");
  if (discoveryMatches(null).length !== 0) throw new Error("Invalid discovery response accepted");
  let rejected = false;
  try { normalizeDiscoveryMatch({id: "bad", teams: ["Only One"]}); } catch { rejected = true; }
  if (!rejected) throw new Error("Invalid team identity accepted");
  return "provider contract verified";
}
