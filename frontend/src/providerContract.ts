export type DiscoveryMatch = Record<string, unknown>;

export interface ResearchFixture {
  fixture_id: string;
  provider: string;
  provider_id: string;
  match_date: string;
  start_utc: string | null;
  teams: string[];
  venue: string | null;
  event_name: string;
  format: string | null;
  gender: string | null;
  status: string | null;
  match: DiscoveryMatch;
}

/** Normalize the read-only discovery API to the existing research UI contract. */
export function normalizeDiscoveryMatch(row: DiscoveryMatch): ResearchFixture {
  const id = row.id ?? row.fixture_id;
  const providerId = row.provider_id ?? row.id;
  const teams = Array.isArray(row.teams) ? row.teams.filter((x): x is string => typeof x === "string") : [];
  if (typeof id !== "string" || !id || typeof providerId !== "string" || !providerId || teams.length !== 2) {
    throw new Error("Fixture identity and two source teams are required");
  }
  return {
    fixture_id: id,
    provider: typeof row.provider === "string" ? row.provider : "unknown",
    provider_id: providerId,
    match_date: typeof row.match_date === "string" ? row.match_date : typeof row.scheduled_date === "string" ? row.scheduled_date : typeof row.start_utc === "string" ? row.start_utc : "",
    start_utc: typeof row.start_utc === "string" ? row.start_utc : null,
    teams,
    venue: typeof row.venue === "string" ? row.venue : null,
    event_name: typeof row.competition === "string" ? row.competition : typeof row.event_name === "string" ? row.event_name : "",
    format: typeof row.format === "string" ? row.format : null,
    gender: typeof row.gender === "string" ? row.gender : null,
    status: typeof row.status === "string" ? row.status : null,
    match: row,
  };
}

export function discoveryMatches(response: unknown): ResearchFixture[] {
  if (!response || typeof response !== "object" || !Array.isArray((response as {matches?: unknown}).matches)) return [];
  return (response as {matches: DiscoveryMatch[]}).matches.map(normalizeDiscoveryMatch);
}
