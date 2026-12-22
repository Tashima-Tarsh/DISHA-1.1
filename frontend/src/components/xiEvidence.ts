export type SourceXIPlayer = { id: string; name: string; role: string };
export type SourceXITeam = { team: string; players: SourceXIPlayer[] };
export type XIEvidenceInput = {
  matchId: string;
  matchDate: string;
  gender: string;
  format: string;
  venue?: string;
  source: string;
  tossWinner?: string;
  tossDecision?: string;
  fresh: boolean;
  teams: SourceXITeam[];
};

export function sourceReportedFixture(input: XIEvidenceInput) {
  const ids = input.teams.flatMap(team => team.players.map(player => player.id));
  const structurallyComplete = input.teams.length === 2 && input.teams.every(team => team.players.length === 11)
    && ids.every(Boolean) && new Set(ids).size === 22
    && input.teams.every(team => team.players.every(player => ["WK", "BAT", "AR", "BOWL"].includes(player.role)));
  const winner = input.teams.find(team => team.team === input.tossWinner);
  const batting = !winner ? undefined : input.tossDecision === "bat"
    ? winner
    : input.teams.find(team => team !== winner);
  const bowling = input.teams.find(team => team !== batting);
  const tossComplete = !!batting && !!bowling && ["bat", "bowl"].includes(input.tossDecision || "");
  const readyForReview = structurallyComplete && tossComplete && input.fresh
    && ["male", "female"].includes(input.gender) && ["T20", "IT20", "ODI"].includes(input.format);
  if (!readyForReview || !batting || !bowling) {
    return { readyForReview: false, xi_status: "source_reported_xi" as const, fixture: null };
  }
  const roster = (team: SourceXITeam) => team.players.map(player => ({ id: player.id, name: player.name, role: player.role }));
  return {
    readyForReview: true,
    xi_status: "source_reported_xi" as const,
    fixture: {
      match_id: input.matchId.replace(/:/g, "-"),
      match_date: input.matchDate.slice(0, 10),
      gender: input.gender,
      format: input.format,
      venue: input.venue,
      source: input.source,
      xi_confirmed: false,
      batting_first_confirmed: false,
      xi_status: "source_reported_xi" as const,
      team_a: roster(batting),
      team_b: roster(bowling),
    },
  };
}

export function attestSourceFixture<T extends { xi_status: string }>(fixture: T, humanConfirmed: boolean) {
  if (!humanConfirmed || fixture.xi_status !== "source_reported_xi") return fixture;
  return { ...fixture, xi_confirmed: true, batting_first_confirmed: true, xi_status: "caller_supplied_xi" };
}
