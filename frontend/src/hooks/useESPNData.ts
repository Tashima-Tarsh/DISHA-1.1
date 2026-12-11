import { useState, useEffect, useCallback } from "react";
import { Match, Player, Venue, TeamForm, League, MatchContext, Lineup } from "../types";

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
            data_quality_status: "verified",
          };

          if (competition.toss) {
            match.toss_winner = competition.toss.winner || "";
            match.toss_decision = competition.toss.decision?.toLowerCase() === "bat" ? "bat" : "bowl";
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
          const role = mapRole(p.role || p.position || "BAT");
          const bowlingType = mapBowlingType(p.bowling_type || p.bowlingStyle || "NA");
          const credits = p.credits ?? p.price ?? 8.0;
          const selectionPct = p.selection_pct ?? p.ownership ?? 0;
          const captainPct = p.captain_pct ?? p.captain_ownership ?? 0;
          const expectedPoints = p.expected_points ?? p.projected_points ?? p.fantasy_points ?? 0;

          players.push({
            id: p.id || `${teamName}_${p.name}`.replace(/\s+/g, "_").toLowerCase(),
            provider_id: p.id || "",
            name: p.name || p.fullName || "Unknown Player",
            team: teamName,
            team_id: squad.team?.id || "",
            role,
            bowling_type: bowlingType,
            credits: typeof credits === "number" ? credits : 8.0,
            historical_points: p.historical_points ?? p.last_5_avg ?? 0,
            selection_pct: typeof selectionPct === "number" ? selectionPct : 0,
            captain_pct: typeof captainPct === "number" ? captainPct : 0,
            batting_style: p.batting_style || p.battingStyle || "Right-hand",
            bowling_style: p.bowling_style || p.bowlingStyle || "Right-arm",
            form: p.form || "moderate",
            expected_batting_position: p.expected_batting_position ?? p.batting_order ?? 0,
            expected_balls_faced: p.expected_balls_faced ?? 0,
            expected_overs_bowled: p.expected_overs_bowled ?? 0,
            expected_points: typeof expectedPoints === "number" ? expectedPoints : 0,
            performance_uncertainty: p.performance_uncertainty ?? 20,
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

      return {
        id: data.id || match.venue_name,
        name: data.name || match.venue_name,
        location: data.location || `${match.venue_city}, ${match.venue_country}`,
        pitch_type: data.pitch_type || "Unknown",
        conditions_favor: data.conditions_favor || "Balanced",
        historical_matches: data.historical_matches ?? 0,
        avg_runs: data.avg_runs ?? 0,
        first_innings_avg: data.first_innings_avg ?? 0,
        second_innings_avg: data.second_innings_avg ?? 0,
        total_wickets: data.total_wickets ?? 0,
        pacer_wickets: data.pacer_wickets ?? 0,
        spinner_wickets: data.spinner_wickets ?? 0,
        pacer_wicket_share: data.pacer_wicket_share ?? 50,
        spinner_wicket_share: data.spinner_wicket_share ?? 50,
        weather: data.weather || "Clear",
        dew_factor: data.dew_factor || "Low",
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

        forms.push({
          team,
          team_id: match.team_ids[i] || "",
          recent_results: data.recent_results || [],
          form_trend: data.form_trend || "moderate",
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

  const loadMatchContext = useCallback(async (match: Match): Promise<MatchContext> => {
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
        data_quality_status: "verified",
      };

      setContext(ctx);
      return ctx;
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load match context");
      console.error("Match context error:", err);
      throw err;
    } finally {
      setLoading(false);
    }
  }, [loadPlayersForMatch, loadVenueForMatch, loadTeamFormForMatch, loadLeaguesForMatch]);

  const getLowOwnershipCaptains = useCallback((players: Player[]): Player[] => {
    return players
      .filter((p) => p.selection_pct < 30)
      .sort((a, b) => b.expected_points - a.expected_points)
      .slice(0, 5);
  }, []);

  const generateGLLineups = useCallback((players: Player[], budget: number): Lineup[] => {
    if (players.length < 11) return [];

    const lowOwnershipCaptains = getLowOwnershipCaptains(players);
    if (lowOwnershipCaptains.length === 0) return [];

    const lineups: Lineup[] = [];

    for (const captain of lowOwnershipCaptains.slice(0, 3)) {
      const viceCandidates = players
        .filter((p) => p.id !== captain.id && p.selection_pct < 40)
        .sort((a, b) => b.expected_points - a.expected_points)
        .slice(0, 3);

      for (const viceCaptain of viceCandidates) {
        const remaining = players.filter((p) => p.id !== captain.id && p.id !== viceCaptain.id);
        const sortedByValue = [...remaining].sort(
          (a, b) => b.expected_points / b.credits - a.expected_points / a.credits
        );

        let selected: Player[] = [captain, viceCaptain];
        let totalCredits = captain.credits + viceCaptain.credits;
        let composition = { wk: 0, bat: 0, ar: 0, bowl: 0 };
        composition[captain.role as keyof typeof composition] += 1;
        composition[viceCaptain.role as keyof typeof composition] += 1;

        for (const p of sortedByValue) {
          if (selected.length >= 11) break;
          if (totalCredits + p.credits > budget) continue;

          const roleCount = composition[p.role as keyof typeof composition];
          const roleMax = p.role === "WK" ? 2 : p.role === "BAT" ? 5 : p.role === "AR" ? 4 : 5;
          if (roleCount >= roleMax) continue;

          selected.push(p);
          totalCredits += p.credits;
          composition[p.role as keyof typeof composition] += 1;
        }

        if (selected.length !== 11) continue;

        const expectedPoints = selected.reduce((s, p) => s + p.expected_points, 0);
        const ownershipPenalty = selected.reduce((s, p) => s + p.selection_pct, 0) / 11;
        const uniquenessScore = Math.max(0, 100 - ownershipPenalty);

        lineups.push({
          id: `gl_${captain.id}_${viceCaptain.id}`,
          players: selected,
          captain,
          vice_captain: viceCaptain,
          total_credits: totalCredits,
          composition,
          expected_points: expectedPoints,
          ownership_penalty: ownershipPenalty,
          uniqueness_score: uniquenessScore,
          match_id: "",
          captain_rationale: `Low ownership (${captain.selection_pct}%) for GL differentiation`,
          vice_captain_rationale: `Low ownership (${viceCaptain.selection_pct}%) for GL differentiation`,
          strategy: "low_ownership_captain_vc",
        });
      }
    }

    return lineups
      .sort((a, b) => b.uniqueness_score - a.uniqueness_score)
      .slice(0, 5);
  }, [getLowOwnershipCaptains]);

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
    getLowOwnershipCaptains,
    generateGLLineups,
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
  if (upper.includes("IN") || upper === "LIVE") return "LIVE";
  if (upper.includes("POST") || upper === "COMPLETED" || upper === "ENDED") return "COMPLETED";
  return "UPCOMING";
}

function mapRole(role: string): "WK" | "BAT" | "AR" | "BOWL" {
  const upper = role.toUpperCase();
  if (upper.includes("WK") || upper.includes("KEEPER")) return "WK";
  if (upper.includes("AR") || upper.includes("ALL-ROUND") || upper.includes("ALLROUND")) return "AR";
  if (upper.includes("BOWL")) return "BOWL";
  return "BAT";
}

function mapBowlingType(type: string): "P" | "S" | "NA" {
  const upper = type.toUpperCase();
  if (upper.includes("PACE") || upper.includes("FAST") || upper.includes("MEDIUM")) return "P";
  if (upper.includes("SPIN") || upper.includes("ORTHODOX") || upper.includes("WRIST")) return "S";
  return "NA";
}
