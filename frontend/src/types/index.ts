export interface Match {
  id: string;
  provider: string;
  provider_id: string;
  name: string;
  short_name: string;
  description: string;
  teams: string[];
  team_ids: string[];
  team_abbreviations: string[];
  competition: string;
  series_id: string;
  format: "ODI" | "T20" | "T10" | "TEST";
  status: "UPCOMING" | "LIVE" | "COMPLETED";
  status_detail: string;
  start_utc: string;
  end_utc?: string;
  venue_name: string;
  venue_city: string;
  venue_country: string;
  toss_winner?: string;
  toss_decision?: "bat" | "bowl";
  scores?: { [key: string]: { score: string; score_info: string } };
  series_slug?: string;
  match_slug?: string;
  source?: string;
  observed_at?: string;
  fetched_at?: string;
  freshness_status?: string;
  is_stale?: boolean;
  data_quality_status?: string;
}

export interface Player {
  id: string;
  provider_id: string;
  name: string;
  team: string;
  team_id?: string;
  role: "WK" | "BAT" | "AR" | "BOWL";
  bowling_type: "P" | "S" | "NA";
  credits: number;
  historical_points: number;
  selection_pct: number;
  captain_pct: number;
  batting_style: string;
  bowling_style: string;
  form: string;
  expected_batting_position: number;
  expected_balls_faced: number;
  expected_overs_bowled: number;
  expected_points: number;
  performance_uncertainty: number;
  venue_avg?: number;
  matchup_strength?: number;
  source?: string;
  observed_at?: string;
}

export interface Lineup {
  id: string;
  players: Player[];
  captain: Player;
  vice_captain: Player;
  total_credits: number;
  composition: { wk: number; bat: number; ar: number; bowl: number };
  expected_points: number;
  ownership_penalty: number;
  uniqueness_score: number;
  match_id: string;
  captain_rationale?: string;
  vice_captain_rationale?: string;
  strategy?: string;
}

export interface Venue {
  id: string;
  name: string;
  location: string;
  pitch_type: string;
  conditions_favor: string;
  historical_matches: number;
  avg_runs: number;
  first_innings_avg: number;
  second_innings_avg: number;
  total_wickets: number;
  pacer_wickets: number;
  spinner_wickets: number;
  pacer_wicket_share: number;
  spinner_wicket_share: number;
  weather: string;
  dew_factor: string;
  source?: string;
  observed_at?: string;
}

export interface TeamForm {
  team: string;
  team_id?: string;
  recent_results: string[];
  form_trend: string;
  wins_last_5: number;
  losses_last_5: number;
  home_advantage: boolean;
  source?: string;
  observed_at?: string;
}

export interface League {
  id: string;
  name: string;
  abbreviation: string;
  total_spots: number;
  filled_spots: number;
  remaining_spots: number;
  occupancy_pct: number;
  entry_fee: number;
  guaranteed_prize_pool: number;
  first_prize: number;
  max_entries_per_user: number;
  paid_ranks: number;
  occupancy_trend: string;
  fill_rate_per_hour: number;
  source?: string;
  observed_at?: string;
}

export interface MatchContext {
  match: Match;
  players: Player[];
  venue: Venue | null;
  teamForm: TeamForm[];
  leagues: League[];
  budget: number;
  source: string;
  observed_at: string;
  data_quality_status: string;
}
