export type Meta = {
  total: number;
  limit: number;
  offset: number;
};

export type PaginatedResponse<T> = {
  data: T[];
  meta: Meta;
};

export type ApiEnvelope<T> = {
  data: T;
  meta?: Partial<Meta>;
};

export type ApiErrorBody = {
  detail: string;
  status_code: number;
};

export type PlayerSummary = {
  player_id: string;
  full_name: string;
  position: string | null;
  team_abbreviation: string | null;
  is_active: boolean;
  career_games_played?: number;
  career_ppg?: number | null;
  career_rpg?: number | null;
  career_apg?: number | null;
  /** Regular Season MVP ladder for mvp_season (requested season, else the latest scored). */
  mvp_season?: string | null;
  mvp_score?: number | null;
  mvp_rank?: number | null;
  /** The newest 10 Regular Season games played (fewer before 10); only on the directory list. */
  last_10_games?: number | null;
  last_10_end_date?: string | null;
  /** Average MVP game score, with no availability penalty, so not an MVP score. */
  last_10_mvp_game_score?: number | null;
  last_10_ppg?: number | null;
  last_10_rpg?: number | null;
  last_10_apg?: number | null;
  /** Null without a full 10 games at 15 minutes a game. */
  last_10_rank?: number | null;
  /** Null until the player also has 5 games before those 10. */
  trend_direction?: PlayerTrend["trend_direction"] | null;
};

/** One player on the MVP score vs salary plot. */
export type PlayerValue = {
  player_id: string;
  full_name: string;
  position?: string | null;
  team_id?: string | null;
  team_abbreviation?: string | null;
  mvp_season: string;
  mvp_score: number;
  mvp_rank: number;
  games_played: number;
  salary: number;
  // The salary's own season, which is not always mvp_season.
  salary_season?: string | null;
};

/** last_10 ranks by the last 10 games' average MVP game score. */
export type PlayerSort = "mvp" | "name" | "last_10";

export type PlayerDetail = PlayerSummary & {
  first_name: string;
  last_name: string;
  height: string | null;
  weight: number | null;
  birth_date: string | null;
  jersey_number?: string | null;
  team_id?: string | null;
  career_games_played: number;
  seasons_played: number;
  first_season?: string | null;
  last_season?: string | null;
  career_ppg: number | null;
  career_rpg: number | null;
  career_apg: number | null;
  current_season_salary?: number | null;
  current_remaining_guaranteed?: number | null;
  current_contract_season?: string | null;
  /** On the current injury report; null when not listed. */
  injury_status?: InjuryStatus | null;
  injury_detail?: string | null;
  injury_description?: string | null;
  injury_update_date?: string | null;
};

export type InjuryStatus = "Out" | "Day To Day" | "Out For Season" | "Listed";

/** A player on the current Basketball-Reference injury report. */
export type PlayerInjury = {
  player_id: string;
  player_name: string | null;
  team_id: string;
  team_abbreviation: string | null;
  injury_status: InjuryStatus;
  injury_detail: string | null;
  description: string;
  update_date: string | null;
  is_notable: boolean;
};

/** A player on one game's injury report, from that game's daily snapshot. */
export type GameInjury = Omit<PlayerInjury, "team_abbreviation"> & {
  game_id: string;
  side: "home" | "away";
  snapshot_date: string;
  /** Once the game is Final, whether they logged minutes; null before. */
  played: boolean | null;
  /** Season averages; null for a player with no games this season. */
  ppg?: number | null;
  apg?: number | null;
};

export type GameLogEntry = {
  game_id?: string;
  game_date: string;
  season?: string;
  opponent_abbreviation: string;
  location: string;
  result: string;
  minutes: number | null;
  points: number | null;
  rebounds: number | null;
  assists: number | null;
  steals?: number | null;
  blocks?: number | null;
  turnovers?: number | null;
  plus_minus?: number | null;
  season_type?: string | null;
  mvp_game_score?: number | null;
  is_back_to_back: boolean;
  /** That morning's injury report for a game he sat out; null if he played or was not listed. */
  injury_status?: InjuryStatus | null;
  injury_detail?: string | null;
};

export type BackToBackStats = {
  player_id: string;
  player_name: string;
  season: string | null;
  total_back_to_backs: number;
  games_played_in_b2b: number;
  games_sat_in_b2b?: number;
  avg_pts_b2b: number | null;
  avg_pts_non_b2b: number | null;
};

export type PlayerComparison = {
  player_id: string;
  full_name: string;
  team_abbreviation?: string | null;
  position?: string | null;
  career_games_played: number;
  seasons_played?: number;
  first_season?: string | null;
  last_season?: string | null;
  career_ppg: number | null;
  career_rpg: number | null;
  career_apg: number | null;
  career_avg_plus_minus?: number | null;
  mvp_season?: string | null;
  mvp_score?: number | null;
  mvp_rank?: number | null;
  playoff_mvp_score?: number | null;
  playoff_mvp_rank?: number | null;
};

export type PlayerSeasonStats = {
  player_id: string;
  season: string;
  games_played: number;
  ppg: number | null;
  rpg: number | null;
  apg: number | null;
};

export type HeadToHeadPlayerAverages = {
  player_id: string;
  full_name: string;
  games: number;
  mpg: number | null;
  ppg: number | null;
  rpg: number | null;
  apg: number | null;
  plus_minus?: number | null;
};

export type HeadToHeadGameLine = {
  player_id: string;
  full_name: string;
  team_abbreviation: string;
  opponent_abbreviation: string;
  location: string;
  result: string;
  minutes: number | null;
  points: number | null;
  rebounds: number | null;
  assists: number | null;
  steals?: number | null;
  blocks?: number | null;
  turnovers?: number | null;
  plus_minus?: number | null;
};

export type HeadToHeadGame = {
  game_id: string;
  game_date: string;
  season: string;
  matchup: string;
  lines: HeadToHeadGameLine[];
};

export type HeadToHeadComparison = {
  games_played: number;
  players: HeadToHeadPlayerAverages[];
  games: HeadToHeadGame[];
};

export type TeamSummary = {
  team_id: string;
  abbreviation: string;
  team_name: string;
  conference: string;
  division: string;
  city?: string;
  nickname?: string;
  wins?: number | null;
  losses?: number | null;
  win_pct?: number | null;
  conference_rank?: number | null;
  division_rank?: number | null;
  record_source?: "official" | "games" | null;
  /** Points per 100 possessions, on the team list only; null before any game with the rebound split. */
  offensive_rating?: number | null;
  defensive_rating?: number | null;
  net_rating?: number | null;
  /** The newest 10 Regular Season games (all of them before 10); null before the first. */
  last_10_wins?: number | null;
  last_10_losses?: number | null;
  last_10_offensive_rating?: number | null;
  last_10_defensive_rating?: number | null;
  last_10_net_rating?: number | null;
  /** The up to 20 games before those 10; null until there are at least 5. */
  earlier_games?: number | null;
  earlier_offensive_rating?: number | null;
  earlier_defensive_rating?: number | null;
  earlier_net_rating?: number | null;
  /** Offense, defense or net moved past the team's usual game-to-game swings. */
  ratings_changed?: boolean | null;
};

export type StandingSummary = {
  season: string;
  season_type?: string | null;
  conference: string;
  conference_rank: number | null;
  division?: string | null;
  division_rank?: number | null;
  wins: number | null;
  losses: number | null;
  win_pct?: number | null;
  games_back: number | null;
  streak?: string | null;
  last_10?: string | null;
};

export type StandingRow = StandingSummary & {
  team_id: string;
  abbreviation: string;
  team_name: string;
  season_type: string;
  as_of_date: string | null;
  division: string;
  division_rank: number | null;
  conference_rank: number | null;
  playoff_seed?: number | null;
  win_pct: number | null;
  streak: string | null;
  last_10: string | null;
  record_source?: "official" | "games" | null;
  /** Net points per 100 possessions this season; null before any game with the rebound split. */
  net_rating?: number | null;
};

export type TeamDetail = TeamSummary & {
  wins?: number;
  losses?: number;
  win_pct?: number;
  season?: string | null;
  arena_name?: string | null;
  arena_latitude?: number | null;
  arena_longitude?: number | null;
  primary_color?: string | null;
  alternate_color?: string | null;
  current_season_payroll?: number | null;
  current_remaining_guaranteed?: number | null;
  current_contract_season?: string | null;
  salary_cap?: number | null;
  luxury_tax?: number | null;
  first_apron?: number | null;
  second_apron?: number | null;
  over_luxury_tax?: boolean | null;
  over_first_apron?: boolean | null;
  over_second_apron?: boolean | null;
  record_season?: string | null;
  season_record?: TeamRecord | null;
  play_in_record?: TeamRecord | null;
  playoff_record?: TeamRecord | null;
  standing?: StandingSummary | null;
};

export type TeamRecord = {
  team_id: string;
  team_name: string;
  wins: number;
  losses: number;
  win_pct: number;
  games?: number;
  filters_applied?: Record<string, unknown>;
};

export type TeamGame = {
  game_id: string;
  season: string;
  season_type?: string;
  game_date: string;
  opponent_team_id?: string | null;
  opponent_abbreviation?: string | null;
  opponent_name?: string | null;
  location?: string | null;
  result?: string | null;
  team_score?: number | null;
  opponent_score?: number | null;
  home_team_id?: string;
  away_team_id?: string;
  home_team_abbreviation?: string;
  away_team_abbreviation?: string;
  home_team_name?: string;
  away_team_name?: string;
  home_score?: number | null;
  away_score?: number | null;
  arena?: string | null;
  arena_city?: string | null;
  score_margin?: number | null;
  is_win?: boolean | null;
};

export type LeagueGame = {
  game_id: string;
  season: string;
  season_type?: string | null;
  game_date: string;
  home_team_id?: string;
  away_team_id?: string;
  home_team_abbreviation?: string;
  away_team_abbreviation?: string;
  home_team_name?: string;
  away_team_name?: string;
  home_score?: number | null;
  away_score?: number | null;
  arena?: string | null;
  arena_city?: string | null;
  score_margin?: number | null;
  winning_team_id?: string | null;
  /** East or West; a playoff series across them is the Finals. */
  home_team_conference?: string | null;
  away_team_conference?: string | null;
  /** The game's number within its playoff series; null outside the playoffs. */
  series_game_number?: number | null;
  /** The game's top highlight headline, when it has one. */
  lead_highlight?: string | null;
  /** The winner's biggest deficit (0 if it never trailed); null without play-by-play. */
  largest_lead_blown?: number | null;
  /** The winner's market WP from that morning's line; null without a captured line. */
  winner_market_wp?: number | null;
};

// A date with Final games, for the results date picker.
export type GameDate = {
  game_date: string;
  season: string;
  game_count: number;
};

/** One date's games by state, for the Games week strip. `live` is tipped by the clock but not Final. */
export type GameDay = {
  date: string;
  total: number;
  final: number;
  live: number;
  scheduled: number;
};

export type SeasonInfo = {
  season: string;
};

export type WarehouseStatus = {
  last_scraped_at: string | null;
  next_scrape_at: string | null;
  player_count: number;
  game_count: number;
  season_count: number;
  first_season: string | null;
  last_season: string | null;
};

/** One thing the rules engine read from the question. Team, opponent and player labels are full names, which is what the page links slug. */
export type NlpEntity = {
  kind: "team" | "opponent" | "player" | "city" | "location" | "topic";
  label: string;
};

/** A near-miss offered back, e.g. a lowercase "was" that might mean the Wizards. */
export type NlpClarify = {
  prompt: string;
  action: string;
  /** The rewritten question to ask if the user accepts. */
  question: string;
};

export type NlpQueryResponse = {
  answer: string;
  data?: Record<string, unknown>[] | null;
  sql?: string | null;
  /** Empty from the LLM backend; only the rules engine fills these. */
  entities?: NlpEntity[];
  follow_ups?: string[];
  clarify?: NlpClarify | null;
  /** False when the sentence already says everything in `data` (one record, one salary). */
  show_data?: boolean;
  /** Index into `data` of the row the question asked about. */
  highlight_row?: number | null;
  /** The key figure, verbatim inside `answer`, to emphasise instead of the whole sentence. */
  value?: string | null;
};

export type SearchPlayersParams = {
  search?: string;
  active?: boolean;
  team_id?: string;
  season?: string;
  sort?: PlayerSort;
  limit?: number;
  offset?: number;
};

export type GameLogParams = {
  season?: string;
  is_back_to_back?: boolean;
  sort?: string;
  order?: "asc" | "desc";
  limit?: number;
  offset?: number;
};

/** One game of a team's season in any state, from that team's side. */
export type TeamSeasonGame = {
  game_id: string;
  season: string;
  season_type?: string | null;
  game_date: string;
  start_time_et?: string | null;
  status: string;
  national_tv?: string | null;
  is_home: boolean;
  opponent_team_id: string;
  opponent_abbreviation?: string | null;
  opponent_name?: string | null;
  /** Null until Final. */
  team_score?: number | null;
  opponent_score?: number | null;
  result?: "W" | "L" | null;
  /** The champion model's pregame estimate for this team. */
  win_probability?: number | null;
  /** Played the day before. */
  is_back_to_back: boolean;
};

/** Which slice of the current Regular Season a TeamStatSplit covers. */
export type TeamStatSplitName = "season" | "last_10" | "home" | "away";

/**
 * One split of a team's current Regular Season, with league ranks (1 = best, so
 * 1st in defensive rating is the fewest points allowed). Possession-based stats
 * (ratings, pace, rebound and turnover rates) count only games_with_possessions
 * and are null, with a null rank, when that is 0.
 */
export type TeamStatSplit = {
  season: string;
  split: TeamStatSplitName;
  games: number;
  wins: number;
  losses: number;
  games_with_possessions: number;
  team_count: number;
  offensive_rating: number | null;
  offensive_rating_rank: number | null;
  defensive_rating: number | null;
  defensive_rating_rank: number | null;
  net_rating: number | null;
  net_rating_rank: number | null;
  pace: number | null;
  pace_rank: number | null;
  points_per_game: number | null;
  points_per_game_rank: number | null;
  opponent_points_per_game: number | null;
  opponent_points_per_game_rank: number | null;
  effective_fg_pct: number | null;
  effective_fg_pct_rank: number | null;
  opponent_effective_fg_pct: number | null;
  opponent_effective_fg_pct_rank: number | null;
  three_pointers_made_per_game: number | null;
  three_pointers_made_per_game_rank: number | null;
  three_point_pct: number | null;
  three_point_pct_rank: number | null;
  three_point_attempt_rate: number | null;
  three_point_attempt_rate_rank: number | null;
  free_throw_rate: number | null;
  free_throw_rate_rank: number | null;
  offensive_rebound_pct: number | null;
  offensive_rebound_pct_rank: number | null;
  defensive_rebound_pct: number | null;
  defensive_rebound_pct_rank: number | null;
  turnover_pct: number | null;
  turnover_pct_rank: number | null;
  opponent_turnover_pct: number | null;
  opponent_turnover_pct_rank: number | null;
  assist_rate: number | null;
  assist_rate_rank: number | null;
};

/** A current player with per-game averages from this team's Regular Season games. */
export type RosterPlayer = {
  player_id: string;
  full_name: string;
  position: string | null;
  jersey_number: string | null;
  season: string | null;
  /** 0, with every average null, for a player yet to play for the team. */
  games_played: number;
  minutes: number | null;
  points: number | null;
  rebounds: number | null;
  assists: number | null;
  steals: number | null;
  blocks: number | null;
  turnovers: number | null;
  three_pointers_made: number | null;
  /** 0-1. */
  true_shooting_pct: number | null;
  plus_minus: number | null;
  /** Average Game Score, the box-score value the MVP ladder uses. */
  game_score: number | null;
  /**
   * League-wide Regular Season MVP ladder, across every team this season. Null
   * when the player has no Regular Season ladder row.
   */
  mvp_score: number | null;
  mvp_rank: number | null;
};

export type TeamGamesParams = {
  season?: string;
  opponent_team_id?: string;
  location?: "home" | "away";
  since_season?: string;
  arena_city?: string;
  season_type?: string;
  limit?: number;
  offset?: number;
};

export type TeamRecordParams = {
  opponent_team_id?: string;
  location?: "home" | "away";
  since_season?: string;
  season?: string;
  arena_city?: string;
  season_type?: string;
};

export type ListTeamsParams = {
  season?: string;
};

export type ListStandingsParams = {
  season?: string;
  conference?: string;
};

export type ListGamesParams = {
  season?: string;
  season_type?: string;
  game_date?: string;
  limit?: number;
  offset?: number;
};

export type ScheduledGame = {
  game_id: string;
  season: string;
  season_type?: string | null;
  game_date: string;
  start_time_et?: string | null;
  status: string;
  home_team_id: string;
  away_team_id: string;
  home_team_abbreviation?: string | null;
  away_team_abbreviation?: string | null;
  home_team_name?: string | null;
  away_team_name?: string | null;
  arena?: string | null;
  arena_city?: string | null;
  arena_state?: string | null;
  // National TV and streaming networks ("ESPN, ABC"); null for a local-only game.
  national_tv?: string | null;
  /**
   * Second night of a back-to-back: the team played the day before. The
   * last_night fields describe that game and are null unless the flag is set;
   * its scores stay null until it is Final.
   */
  home_is_back_to_back?: boolean;
  home_last_night_opponent_abbreviation?: string | null;
  home_last_night_was_home?: boolean | null;
  home_last_night_score?: number | null;
  home_last_night_opponent_score?: number | null;
  away_is_back_to_back?: boolean;
  away_last_night_opponent_abbreviation?: string | null;
  away_last_night_was_home?: boolean | null;
  away_last_night_score?: number | null;
  away_last_night_opponent_score?: number | null;
  prediction_model_version?: string | null;
  home_win_probability?: number | null;
  away_win_probability?: number | null;
  prediction_as_of?: string | null;
  market_home_wp?: number | null;
  home_moneyline?: number | null;
  away_moneyline?: number | null;
  home_spread?: number | null;
  odds_bookmaker_count?: number | null;
  odds_updated_at?: string | null;
  /** The game's injury report in numbers: ruled out, and everyone else listed. */
  injuries_out?: number;
  injuries_listed?: number;
  /** A key player is Out or Day To Day, which fills the schedule's Injuries cell. */
  has_key_injury?: boolean;
  /** Key players ruled out; any at all turns that cell red. */
  key_players_out?: number;
};

/** One game in any state, for the game page. */
export type GameDetail = ScheduledGame & {
  /** Null until the game is Final. */
  home_score: number | null;
  away_score: number | null;
  /** Each team's W-L in this season and season type entering the game. */
  home_wins: number;
  home_losses: number;
  away_wins: number;
  away_losses: number;
  /** Current form; null once the game is Final, since there is no as-of history. */
  home_streak: string | null;
  home_last_10: string | null;
  away_streak: string | null;
  away_last_10: string | null;
  /** The game's lead highlight, once it is Final. */
  lead_highlight: string | null;
  lead_highlight_detail: string | null;
  /** "Knicks", for headlines. */
  home_team_nickname?: string | null;
  away_team_nickname?: string | null;
  /** East or West; a playoff series across them is the Finals. */
  home_team_conference?: string | null;
  away_team_conference?: string | null;
  /** Null unless the game is Final with a captured pregame line. */
  is_upset?: boolean | null;
  /** The winner's market win probability from that morning's line. */
  winner_market_wp?: number | null;
  model_called_upset?: boolean | null;
  /** Why the live model said what it did; null for predictions stored before breakdowns were. */
  prediction_breakdown?: PredictionBreakdown | null;
};

/** strength and home_court always; the rest only from Elo v2 / v3. */
export type BreakdownKey = "strength" | "home_court" | "confidence" | "back_to_back" | "injuries";

export type BreakdownPart = {
  key: BreakdownKey;
  /** Points of spread this part adds; positive favours the home team. */
  points: number;
};

/** What the model weighed on the run that wrote a prediction. */
export type ModelSettings = {
  home_court_points: number;
  /** The raw tally the home edge was learned from; null for a fixed home edge. */
  home_games?: number | null;
  home_win_rate?: number | null;
  /** Elo v2 / v3 only: weight on Elo v1, below 1 pulls toward 50%. */
  confidence?: number | null;
  /** Points per back-to-back and per injury_unit, home minus away: a cost is negative. */
  back_to_back_points?: number | null;
  injury_points?: number | null;
  injury_unit?: "notable_player" | "injury_score" | null;
};

/** A pregame win probability split into parts that add up to the model's line. */
export type PredictionBreakdown = {
  points_per_logit: number;
  parts: BreakdownPart[];
  settings: ModelSettings;
};

/** The live model's settings on its newest run. */
export type LiveModelWeights = {
  model_version: string;
  as_of: string;
  settings: ModelSettings;
};

export type ScorecardRow = {
  season: string;
  model_name: string;
  model_version: string;
  is_champion: boolean;
  n: number;
  logloss?: number | null;
  brier?: number | null;
  accuracy?: number | null;
  home_always_accuracy?: number | null;
  calibration_error?: number | null;
  market_n?: number | null;
  market_logloss?: number | null;
  market_brier?: number | null;
};

export type PredictionScorecard = {
  champion_model_version?: string | null;
  rows: ScorecardRow[];
};

/** How often home teams won, by what the live model said. */
export type CalibrationBucket = {
  bucket: string;
  predicted: number;
  actual: number;
  n: number;
};

/** One graded game from the live model. */
export type PredictionGame = {
  game_id: string;
  game_date: string;
  home_team_abbreviation: string | null;
  away_team_abbreviation: string | null;
  /** Home win probability, 0 to 1. */
  model_wp: number;
  home_won: boolean;
};

export type ListScheduleParams = {
  season?: string;
  status?: string;
  from_date?: string;
  team_id?: string;
  opponent_team_id?: string;
  location?: "home" | "away";
  arena_city?: string;
  limit?: number;
  offset?: number;
};

export type PlayByPlayEvent = {
  game_id: string;
  action_number: number;
  period: number | null;
  clock: string | null;
  clock_remaining_seconds?: number | null;
  elapsed_seconds: number;
  score_home: number;
  score_away: number;
  score_differential: number;
  home_points?: number | null;
  away_points?: number | null;
  points_scored?: number | null;
  scoring_side?: string | null;
  team_id?: string | null;
  player_id?: string | null;
  player_name?: string | null;
  action_type?: string | null;
  sub_type?: string | null;
  description?: string | null;
};

export type GameCollapse = {
  game_id: string;
  season?: string | null;
  game_date?: string | null;
  home_team_abbreviation?: string | null;
  home_score?: number | null;
  away_team_abbreviation?: string | null;
  away_score?: number | null;
  largest_lead_blown: number;
  blown_lead_team_abbreviation?: string | null;
  comeback_team_abbreviation?: string | null;
  blown_lead_period?: number | null;
  winner_margin_entering_fourth?: number | null;
  lead_changes?: number | null;
  overtime_periods?: number | null;
};

// A Final game the market underdog won, biggest surprise first.
export type GameUpset = {
  game_id: string;
  season: string;
  season_type?: string | null;
  game_date: string;
  home_team_id: string;
  home_team_abbreviation?: string | null;
  away_team_id: string;
  away_team_abbreviation?: string | null;
  home_score?: number | null;
  away_score?: number | null;
  winning_team_id?: string | null;
  winner_location?: string | null;
  /** The morning line, not a true close. */
  winner_market_wp: number;
  /** The champion model's pregame WP for the winner, when it scored the game. */
  model_winner_wp?: number | null;
  upset_magnitude: number;
  upset_rank?: number | null;
  model_called_upset?: boolean | null;
  /** No-vig American price for the winner on that line, e.g. 1100 for +1100. */
  winner_fair_moneyline?: number | null;
  /** Each team's W-L in this season and season type entering the game. */
  home_wins?: number | null;
  home_losses?: number | null;
  away_wins?: number | null;
  away_losses?: number | null;
  /** Notable players ruled out; empty when none were. */
  home_notable_out?: string[];
  away_notable_out?: string[];
};

// A Final game ranked by how close it finished.
export type ClosestGame = {
  game_id: string;
  season?: string | null;
  game_date?: string | null;
  home_team_abbreviation?: string | null;
  home_score: number;
  away_team_abbreviation?: string | null;
  away_score: number;
  winning_team_abbreviation?: string | null;
  final_margin: number;
  /** Null when the game has no play-by-play to count them from. */
  lead_changes?: number | null;
  overtime_periods?: number | null;
};

// A Final game ranked by its winning margin.
export type LargestMarginGame = {
  game_id: string;
  season?: string | null;
  game_date?: string | null;
  home_team_abbreviation?: string | null;
  home_score: number;
  away_team_abbreviation?: string | null;
  away_score: number;
  winning_team_abbreviation?: string | null;
  final_margin: number;
  /** Null when the game has no play-by-play to tell. */
  is_wire_to_wire?: boolean | null;
};

// One Basketball-Reference transactions-log entry. The description is free
// prose; only the participants Baseline matched are safe to link.
export type Transaction = {
  transaction_key: string;
  transaction_date: string;
  season: string;
  description: string;
  team_count: number;
  player_count: number;
  source_url: string;
  team_names: string[];
  team_abbreviations: string[];
  player_names: string[];
  /** Players matched to a Baseline UUID, under Baseline's name for them. */
  linked_player_names: string[];
};

// A game's lead highlight for the day; the featured few are the home page cards.
export type GameFlow = {
  game_id: string;
  season: string;
  game_date: string;
  home_team_id: string;
  home_team_abbreviation?: string | null;
  home_team_name?: string | null;
  home_primary_color?: string | null;
  home_alternate_color?: string | null;
  home_score?: number | null;
  away_team_id: string;
  away_team_abbreviation?: string | null;
  away_team_name?: string | null;
  away_primary_color?: string | null;
  away_alternate_color?: string | null;
  away_score?: number | null;
  winning_team_id?: string | null;
  winning_team_abbreviation?: string | null;
  winner_location?: string | null;
  has_play_by_play: boolean;
  scoring_play_count?: number | null;
  max_home_lead?: number | null;
  max_away_lead?: number | null;
  max_lead?: number | null;
  lead_changes?: number | null;
  ties?: number | null;
  home_lead_seconds?: number | null;
  away_lead_seconds?: number | null;
  tied_seconds?: number | null;
  home_lead_pct?: number | null;
  away_lead_pct?: number | null;
  tied_pct?: number | null;
  game_elapsed_seconds?: number | null;
  biggest_run_team_abbreviation?: string | null;
  biggest_run_winner_points?: number | null;
  biggest_run_opponent_points?: number | null;
  biggest_run_start_seconds?: number | null;
  biggest_run_end_seconds?: number | null;
  biggest_run_label?: string | null;
  final_period?: number | null;
  overtime_periods?: number | null;
  went_to_overtime?: boolean | null;
  largest_lead_blown?: number | null;
  blown_lead_team_abbreviation?: string | null;
  comeback_team_abbreviation?: string | null;
  blown_lead_period?: number | null;
  blown_lead_elapsed_seconds?: number | null;
  is_wire_to_wire?: boolean | null;
  winner_halftime_margin?: number | null;
  winner_margin_entering_fourth?: number | null;
};

export type SocialFlair = {
  author_flair?: string | null;
  flair_scope?: string | null;
  flair_team_abbreviation?: string | null;
  flair_team_name?: string | null;
};

export type SocialPost = SocialFlair & {
  reddit_id: string;
  subreddit: string;
  title: string;
  author: string | null;
  score: number;
  num_comments: number;
  created_utc: string;
  permalink: string;
  url: string | null;
  flair: string | null;
  is_self: boolean;
  scraped_at: string;
  tag: string | null;
  source: string | null;
  content_type: string;
  is_contested: boolean;
  discussion_ratio: number;
  captured_comment_count: number;
  top_comment_score: number | null;
  captured_comment_score: number | null;
  // Null when score is 0: a ratio against a zero score is undefined, not infinite.
  top_comment_leverage: number | null;
  comment_concentration: number | null;
  player_mentions: string[];
  team_mentions: string[];
};

export type SocialPostDetail = SocialPost & { selftext: string | null };

export type SocialComment = SocialFlair & {
  reddit_id: string;
  post_reddit_id: string;
  parent_id: string | null;
  author: string | null;
  body: string | null;
  score: number;
  created_utc: string;
  permalink: string;
  is_top_level: boolean;
  is_removed: boolean;
};

export type SocialSummary = {
  post_count: number;
  author_count: number;
  reported_comment_count: number;
  captured_comment_count: number;
  contested_post_count: number;
  total_score: number;
  top_score: number | null;
  first_post_at: string | null;
  last_post_at: string | null;
  last_scraped_at: string | null;
};

export type SocialLeader = {
  key: string;
  post_count: number;
  self_post_count: number;
  link_post_count: number;
  total_score: number;
  top_score: number;
  avg_score: number;
  median_score: number;
  total_comments: number;
  median_comments: number;
  median_discussion_ratio: number;
};

export type SocialFacet = {
  key: string;
  post_count: number;
  contested_post_count: number;
};

export type SocialEntity = {
  entity_id: string;
  entity_name: string;
  entity_abbreviation: string | null;
  /** Team nickname ("Lakers"); null for players. */
  entity_nickname?: string | null;
  post_count: number;
  comment_count: number;
  total_post_score: number;
  top_post_score: number | null;
  primary_color: string | null;
  alternate_color: string | null;
};

export type SocialFanbase = {
  flair_scope: string;
  flair_team_id: string | null;
  flair_team_abbreviation: string | null;
  flair_team_nickname: string | null;
  label: string;
  document_count: number;
  post_count: number;
  comment_count: number;
  author_count: number;
  primary_color: string | null;
  alternate_color: string | null;
};

export type SocialWindowParams = {
  from_date?: string;
  to_date?: string;
  subreddit?: string;
};

export type ListSocialPostsParams = SocialWindowParams & {
  tag?: string;
  source?: string;
  content_type?: string;
  contested?: boolean;
  search?: string;
  sort?: string;
  limit?: number;
  offset?: number;
};

export type BoxScoreRow = {
  player_id: string;
  player_name: string | null;
  team_id: string;
  team_abbreviation: string | null;
  team_name: string | null;
  location: string | null;
  minutes: number | null;
  points: number | null;
  rebounds: number | null;
  assists: number | null;
  field_goals_made: number | null;
  field_goals_attempted: number | null;
  field_goal_pct: number | null;
  three_pointers_made: number | null;
  three_pointers_attempted: number | null;
  three_point_pct: number | null;
  free_throws_made: number | null;
  free_throws_attempted: number | null;
  free_throw_pct: number | null;
  /** Null when the player attempted no shots, rather than a misleading zero. */
  true_shooting_pct: number | null;
  plus_minus: number | null;
  /** Game-level MVP score: box score scaled up in a win, down in a loss. */
  mvp_game_score?: number | null;
};

export type ChatQuota = {
  daily_limit: number;
  remaining: number;
  resets_at: string;
  /** Questions one conversation may hold. */
  max_turns: number;
};

export type AccountProfile = {
  user: {
    user_id: string;
    provider: string;
    display_name: string | null;
    status: string;
    /** An IANA name from `TIMEZONES`, or null for the Eastern default. */
    timezone: string | null;
    created_at: string;
    last_seen_at: string;
  };
  chat: ChatQuota;
  /** In the order the account set. Only teams can be followed so far. */
  follows: Follow[];
};

/** A team the account follows. Name and abbreviation are null if it left the league. */
export type Follow = {
  entity_type: "team" | "player";
  entity_id: string;
  name: string | null;
  abbreviation: string | null;
  created_at: string;
};

export type ChatTurn = { role: "user" | "assistant"; content: string };

export type ChatReply = {
  answer: string;
  data: Record<string, unknown>[];
  /** Which tool the rows came from. */
  source: string | null;
  backend: "llm" | "rules";
  quota: ChatQuota;
};

export type PickResult = "pending" | "won" | "lost" | "void";

export type UserPick = {
  game_id: string;
  picked_team_id: string;
  /** Optional. Null is a pick that only counts toward the record. */
  stake: number | null;
  /** The consensus price when the pick was saved, which a stake settles at. */
  moneyline: number | null;
  result: PickResult;
  /** Winnings, the stake as a negative, or null while open, void or unstaked. */
  profit: number | null;
  /** Did the model's favourite win? Null while open or when the model had no pick. */
  model_correct: boolean | null;
  /** Did the market underdog win? Null when no pregame line was captured. */
  is_upset?: boolean | null;
  /** The picked side's no-vig market probability. Null with no captured line. */
  market_wp?: number | null;
  game_date: string | null;
  start_time_et: string | null;
  game_status: string | null;
  home_team_id: string | null;
  home_team_abbreviation: string | null;
  home_score: number | null;
  away_team_id: string | null;
  away_team_abbreviation: string | null;
  away_score: number | null;
  created_at: string;
  updated_at: string;
};

export type PickSummary = {
  wins: number;
  losses: number;
  pending: number;
  /** What settled stakes have won less what they lost. There is no balance. */
  net: number;
  /** Riding on picks that have not finished. */
  staked_open: number;
  /** Net picks ahead of (or behind) the model over `model_games` settled games. */
  vs_model: number;
  model_games: number;
  /** Settled picks that had a market line; the others count toward neither figure. */
  market_games: number;
  /** How many of those the odds expected to win: the sum of each side's no-vig probability. */
  expected_wins: number;
  /** Wins among them less `expected_wins`. */
  vs_market: number;
};

export type PickSheet = { summary: PickSummary; picks: UserPick[] };

/** Switchable features, keyed by flag. A missing key means off. */
export type FeatureFlags = Record<string, boolean>;

export type PlayerTrendStatKey =
  | "mvp_game_score"
  | "game_score"
  | "points"
  | "rebounds"
  | "assists"
  | "steals"
  | "blocks"
  | "three_pointers_made"
  | "turnovers"
  | "true_shooting_pct"
  | "plus_minus"
  | "minutes";

/** One stat's last-10 average against the up to 20 games before them (TS% is a 0-1 rate). */
export interface PlayerTrendStat {
  stat: PlayerTrendStatKey;
  /** Null only for TS% over a window with no shot attempts. */
  last_10: number | null;
  baseline: number | null;
  season: number | null;
  /** last_10 minus baseline. */
  change: number | null;
  /** The change over its standard error; null when there are too few games to test. */
  z: number | null;
  /** The change beats normal game-to-game swings. Only these get an arrow or a colour. */
  changed: boolean;
  /** The window's per-game values, oldest first. TS% is null for a game without a shot. */
  games: (number | null)[];
}

/**
 * A player's newest Regular Season games against their earlier ones. Only
 * served once the player has enough games and minutes, so the direction and
 * rank are always set; `GET /players/{id}/trend` is null before that.
 */
export interface PlayerTrend {
  player_id: string;
  full_name: string;
  team_id: string;
  season: string;
  games_played: number;
  window_games: number;
  baseline_games: number;
  window_start_date: string;
  window_end_date: string;
  /** From the MVP game score change. */
  trend_direction: "up" | "down" | "steady";
  /** League rank by MVP game score change, 1 = the biggest riser. */
  trend_rank: number;
  /** MVP game score first. */
  stats: PlayerTrendStat[];
}
