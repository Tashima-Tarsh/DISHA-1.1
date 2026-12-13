type Lifecycle = {
  match_id: string;
  lifecycle_state: string;
  toss?: { winner: string; decision: string };
  confirmed_xi?: { home: string[]; away: string[] };
};

type Member = { id: string; name: string; team: string };
export type RegisteredLineup = {
  match_id: string;
  players: Member[];
  captain: Member;
  vice_captain: Member;
  total_credits: number;
  projected_points: number;
};
type Result = { match_id: string; lineup: RegisteredLineup };

export function confirmedPlayers(match: string, state: Lifecycle) {
  const xi = state.confirmed_xi;
  if (state.match_id !== match || !["XI_CONFIRMED", "FINAL_ANALYSIS", "TEAM_GENERATED"].includes(state.lifecycle_state)
      || !state.toss?.winner?.trim() || !["bat", "bowl"].includes(state.toss.decision)
      || !Array.isArray(xi?.home) || !Array.isArray(xi.away) || xi.home.length !== 11 || xi.away.length !== 11) {
    throw new Error("Record the toss and confirm both playing XIs for this match first.");
  }
  const ids = new Set([...xi.home, ...xi.away]);
  if (ids.size !== 22 || [...ids].some(id => typeof id !== "string" || !id.trim() || id.trim() !== id)) {
    throw new Error("The confirmed XIs require 22 distinct player IDs.");
  }
  return ids;
}

export function checkedLineup(match: string, eligible: Set<string>, result: Result) {
  const team = result.lineup;
  const chosen = new Set(team?.players?.map(p => p.id));
  if (result.match_id !== match || team?.match_id !== match || team.players?.length !== 11 || chosen.size !== 11
      || [...chosen].some(id => !eligible.has(id)) || !chosen.has(team.captain?.id)
      || !chosen.has(team.vice_captain?.id) || team.captain.id === team.vice_captain.id
      || !Number.isFinite(team.total_credits) || team.total_credits < 0
      || !Number.isFinite(team.projected_points)) {
    throw new Error("The optimizer returned an invalid lineup for this match.");
  }
  return team;
}

export async function generateRegisteredTeam(match: string, token: string) {
  const headers = { Authorization: "Bearer " + token };
  const state = await fetch("/api/v1/match/lifecycle/" + encodeURIComponent(match), {
    headers, cache: "no-store", redirect: "error",
  });
  if (!state.ok) throw new Error("Match lookup failed (" + state.status + "). Check registration and sign-in.");
  const ids = confirmedPlayers(match, await state.json());
  const response = await fetch("/api/v1/lineup/one-best-gl", {
    method: "POST", redirect: "error", headers: { ...headers, "Content-Type": "application/json" },
    body: JSON.stringify({ match_id: match }),
  });
  if (!response.ok) throw new Error("Optimization failed (" + response.status + "). Check eligibility and constraints.");
  return checkedLineup(match, ids, await response.json());
}

export async function saveRegisteredTeam(match: string, team: RegisteredLineup, token: string) {
  const response = await fetch("/api/v1/lineup/teams/save", {
    method: "POST", redirect: "error",
    headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
    body: JSON.stringify({
      match_id: match, team_name: "One best GL", mode: "one_best_gl",
      lineup_payload: team, credits_consumed: team.total_credits,
      expected_points: team.projected_points,
    }),
  });
  if (!response.ok) throw new Error("Team save failed (" + response.status + "). Check the confirmed XI and sign-in.");
  const saved = await response.json();
  if (saved.status !== "saved" || saved.match_id !== match || typeof saved.team_id !== "string" || !saved.team_id) {
    throw new Error("The save response did not include a valid team identifier.");
  }
  const retrieved = await fetch("/api/v1/lineup/teams/saved/" + encodeURIComponent(saved.team_id)
    + "?match_id=" + encodeURIComponent(match), {
    headers: { Authorization: "Bearer " + token }, cache: "no-store", redirect: "error",
  });
  if (!retrieved.ok) throw new Error("Saved team retrieval failed (" + retrieved.status + ").");
  const result = await retrieved.json();
  const canonical = (lineup: unknown) => typeof lineup === "object" && lineup !== null
    ? JSON.stringify(Object.fromEntries(Object.entries(lineup).sort(([a], [b]) => a.localeCompare(b)))) : "";
  if (result.team?.team_id !== saved.team_id || result.team.match_id !== match
      || canonical(result.team.lineup) !== canonical(team)) {
    throw new Error("Retrieved team does not match the generated lineup.");
  }
  return saved.team_id as string;
}
