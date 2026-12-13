import { useState, useEffect, useCallback } from "react";
import { Match, Player, Venue, TeamForm, League, MatchContext } from "../types";

const ESPN_API_BASE = "https://site.api.espn.com/apis/site/v2/sports/cricket";
const GL_BUDGET_MIN = 83;
const GL_BUDGET_MAX = 84;

export function useESPNData() {
  const [matches, setMatches] = useState<Match[]>([]);
  const [context, setContext] = useState<MatchContext | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadMatches = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await fetch(`${ESPN_API_BASE}/8039/scoreboard`);
      if (!response.ok) throw new Error(`ESPN scoreboard failed: ${response.status}`);
      const data = await response.json();

      const espnMatches: Match[] = [];
      if (data.events) {
        for (const event of data.events) {
          const competition = event.competitions?.[0];
          if (!competition) continue;

          const competitors = competition.competitors || [];
          const teams = competitors.map((c: any) => c.team?.name || c.team?.displayName || "Unknown");
          const teamIds = competitors.map((c: any) => c.team?.id || "");
          const teamAbbrevs = competitors.map((c: any) => c.team?.abbreviation || "");

          const format = mapFormat(competition.class?.generalClassCard);
          const venue = competition.venue;
          const status = mapStatus(competition.status?.type?.state);

          const match: Match = {
            id: event.id,
            provider: "espncricinfo",
            provider_id: event.id,
            name: event.name,
            short_name: event.shortName,
            description: event.description,
            teams,
            team_ids: teamIds,
            team_abbreviations: teamAbbrevs,
            competition: event.season?.name || "Unknown Series",
            series_id: event.season?.type?.toString() || "",
            format,
            status,
            status_detail: competition.status?.type?.description || "",
            start_utc: event.date,
            end_utc: event.endDate,
            venue_name: venue?.fullName || "TBD",
            venue_city: venue?.address?.city || "",
            venue_country: venue?.address?.country || "",
            series_slug: event.season?.slug,
            match_slug: event.slug,
            source: "espncricinfo",
            observed_at: new Date().toISOString(),
            fetched_at: new Date().toISOString(),
            freshness_status: "fresh",
            is_stale: false,
            data_quality_status: "provider_reported",
          };

          const decision = competition.toss?.decision?.toLowerCase();
          if (competition.toss?.winner && ["bat", "bowl", "field"].includes(decision)) {
            match.toss_winner = competition.toss.winner || "";
            match.toss_decision = decision === "bat" ? "bat" : "bowl";
          }

          if (status === "LIVE") {
            match.scores = {};
            competitors.forEach((c: any, i: number) => {
              match.scores![i] = {
                score: c.score || "",
                score_info: "",
              };
            });
          }

          espnMatches.push(match);
        }
      }

      setMatches(espnMatches);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load matches from ESPN");
      console.error("ESPN matches error:", err);
    } finally {
      setLoading(false);
    }
  }, []);

  const loadPlayersForMatch = useCallback(async (matchId: string): Promise<Player[]> => {
    try {
      const response = await fetch(`${ESPN_API_BASE}/leagues/8039/events/${matchId}`);
      if (!response.ok) throw new Error(`ESPN match details failed: ${response.status}`);
      const data = await response.json();

      const players: Player[] = [];

      const squads = data.squads || data.playing_xi || data.competitions?.[0]?.competitors || [];
      for (const squad of squads) {
        const teamName = squad.team?.name || squad.team?.displayName || "Unknown";
        const playerList = squad.players || squad.squad || [];

        for (const p of playerList) {
          const role = mapRole(p.role || p.position || "");
          if (!role || !p.id || !(p.name || p.fullName) || players.some(player => player.id === String(p.id))) {
            throw new Error("Missing or duplicate ESPN player identity, name or role.");
          }
          const bowlingType = mapBowlingType(p.bowling_type || p.bowlingStyle || "NA");
          const credits = p.credits ?? p.price;
          const selectionPct = p.selection_pct ?? p.ownership;
          const captainPct = p.captain_pct ?? p.captain_ownership ?? 0;
          const expectedPoints = p.expected_points ?? p.projected_points;

          if (!Number.isFinite(credits) || credits <= 0 || !Number.isFinite(selectionPct)
              || selectionPct < 0 || selectionPct > 100 || !Number.isFinite(expectedPoints)) {
            throw new Error("ESPN does not supply complete fantasy credits, ownership and projections for this match.");
          }
          players.push({
            id: String(p.id),
            provider_id: p.id || "",
            name: p.name || p.fullName || "Unknown Player",
            team: teamName,
            team_id: squad.team?.id || "",
            role,
            bowling_type: bowlingType,
            credits,
            historical_points: p.historical_points ?? p.last_5_avg,
            selection_pct: selectionPct,
            captain_pct: typeof captainPct === "number" ? captainPct : 0,
            batting_style: p.batting_style || p.battingStyle || "Unknown",
            bowling_style: p.bowling_style || p.bowlingStyle || "Unknown",
            form: p.form || "Unknown",
            expected_batting_position: p.expected_batting_position ?? p.batting_order ?? 0,
            expected_balls_faced: p.expected_balls_faced ?? 0,
            expected_overs_bowled: p.expected_overs_bowled ?? 0,
            expected_points: expectedPoints,
            performance_uncertainty: p.performance_uncertainty,
            source: "espncricinfo",
            observed_at: new Date().toISOString(),
          });
        }
      }

      if (players.length === 0) {
        throw new Error(`No players found for match ${matchId}`);
      }

      return players;
    } catch (err) {
      console.error(`Failed to load players for match ${matchId}:`, err);
      throw err;
    }
  }, []);

  const loadVenueForMatch = useCallback(async (match: Match): Promise<Venue | null> => {
    try {
      const response = await fetch(`${ESPN_API_BASE}/venue/${encodeURIComponent(match.venue_name)}`);
      if (!response.ok) return null;
      const data = await response.json();

      if (![data.first_innings_avg, data.second_innings_avg, data.pacer_wicket_share, data.spinner_wicket_share].every(Number.isFinite)) return null;
      return {
        id: data.id || match.venue_name,
        name: data.name || match.venue_name,
        location: data.location || `${match.venue_city}, ${match.venue_country}`,
        pitch_type: data.pitch_type || "Unknown",
        conditions_favor: data.conditions_favor || "Unknown",
        historical_matches: data.historical_matches ?? 0,
        avg_runs: data.avg_runs ?? 0,
        first_innings_avg: data.first_innings_avg,
        second_innings_avg: data.second_innings_avg,
        total_wickets: data.total_wickets ?? 0,
        pacer_wickets: data.pacer_wickets ?? 0,
        spinner_wickets: data.spinner_wickets ?? 0,
        pacer_wicket_share: data.pacer_wicket_share,
        spinner_wicket_share: data.spinner_wicket_share,
        weather: data.weather || "Unknown",
        dew_factor: data.dew_factor || "Unknown",
        source: "espncricinfo",
        observed_at: new Date().toISOString(),
      };
    } catch (err) {
      console.error("Venue load error:", err);
      return null;
    }
  }, []);

  const loadTeamFormForMatch = useCallback(async (match: Match): Promise<TeamForm[]> => {
    const forms: TeamForm[] = [];
    for (let i = 0; i < match.teams.length; i++) {
      const team = match.teams[i];
      try {
        const response = await fetch(`${ESPN_API_BASE}/teams/${match.team_ids[i]}/form`);
        if (!response.ok) continue;
        const data = await response.json();

        if (![data.wins_last_5, data.losses_last_5].every(Number.isInteger)) continue;
        forms.push({
          team,
          team_id: match.team_ids[i] || "",
          recent_results: data.recent_results || [],
          form_trend: data.form_trend || "Unknown",
          wins_last_5: data.wins_last_5 ?? 0,
          losses_last_5: data.losses_last_5 ?? 0,
          home_advantage: data.home_advantage ?? false,
          source: "espncricinfo",
          observed_at: new Date().toISOString(),
        });
      } catch (err) {
        console.error(`Form load error for ${team}:`, err);
      }
    }
    return forms;
  }, []);

  const loadLeaguesForMatch = useCallback(async (): Promise<League[]> => {
    try {
      const response = await fetch(`${ESPN_API_BASE}/leagues`);
      if (!response.ok) return [];
      const data = await response.json();
      return data.leagues || data || [];
    } catch (err) {
      console.error("Leagues load error:", err);
      return [];
    }
  }, []);

  const loadMatchContext = useCallback(async (match: Match): Promise<MatchContext | null> => {
    setContext(null);
    setLoading(true);
    setError(null);
    try {
      const [players, venue, teamForm, leagues] = await Promise.all([
        loadPlayersForMatch(match.id),
        loadVenueForMatch(match),
        loadTeamFormForMatch(match),
        loadLeaguesForMatch(),
      ]);

      const ctx: MatchContext = {
        match,
        players,
        venue,
        teamForm,
        leagues,
        budget: GL_BUDGET_MAX,
        source: "espncricinfo",
        observed_at: new Date().toISOString(),
        data_quality_status: "provider_reported",
      };

      setContext(ctx);
      return ctx;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load match context");
      return null;
    } finally {
      setLoading(false);
    }
  }, [loadPlayersForMatch, loadVenueForMatch, loadTeamFormForMatch, loadLeaguesForMatch]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadMatches();
    }, 0);
    return () => window.clearTimeout(timer);
  }, [loadMatches]);

  return {
    matches,
    context,
    loading,
    error,
    loadMatchContext,
    GL_BUDGET_MIN,
    GL_BUDGET_MAX,
  };
}

function mapFormat(classCard: string | undefined): "ODI" | "T20" | "T10" | "TEST" {
  if (!classCard) return "T20";
  const upper = classCard.toUpperCase();
  if (upper.includes("T10")) return "T10";
  if (upper.includes("ODI")) return "ODI";
  if (upper.includes("TEST")) return "TEST";
  return "T20";
}

function mapStatus(state: string | undefined): "UPCOMING" | "LIVE" | "COMPLETED" {
  if (!state) return "UPCOMING";
  const upper = state.toUpperCase();
  if (upper === "IN" || upper === "IN_PROGRESS" || upper === "LIVE") return "LIVE";
  if (upper.includes("POST") || upper === "COMPLETED" || upper === "ENDED") return "COMPLETED";
  return "UPCOMING";
}

function mapRole(role: string): Player["role"] | undefined {
  const upper = role.toUpperCase();
  if (upper.includes("WK") || upper.includes("KEEPER")) return "WK";
  if (upper === "AR" || upper.includes("ALL-ROUND") || upper.includes("ALLROUND")) return "AR";
  if (upper.includes("BOWL")) return "BOWL";
  if (upper.includes("BAT")) return "BAT";
}

function mapBowlingType(type: string): "P" | "S" | "NA" {
  const upper = type.toUpperCase();
  if (upper.includes("PACE") || upper.includes("FAST") || upper.includes("MEDIUM")) return "P";
  if (upper.includes("SPIN") || upper.includes("ORTHODOX") || upper.includes("WRIST")) return "S";
  return "NA";
}
