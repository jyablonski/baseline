#!/usr/bin/env bash
# Seed Postgres, run dbt, and assert gold mart outputs.
# Source tables come from Alembic (compose migrate) before this script runs.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

: "${POSTGRES_HOST:=localhost}"
: "${POSTGRES_PORT:=5432}"
: "${POSTGRES_DB:=nba}"
: "${POSTGRES_USER:=nba_user}"
: "${POSTGRES_PASSWORD:=nba_pass}"

export PGPASSWORD="$POSTGRES_PASSWORD"
PSQL=(psql -h "$POSTGRES_HOST" -p "$POSTGRES_PORT" -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1)

echo "==> waiting for postgres at ${POSTGRES_HOST}:${POSTGRES_PORT}"
for _ in $(seq 1 60); do
  if "${PSQL[@]}" -c "SELECT 1" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done
"${PSQL[@]}" -c "SELECT 1" >/dev/null

echo "==> seeding sample rows"
"${PSQL[@]}" -f "$ROOT/e2e/seed.sql"

echo "==> dbt deps / build"
# Image build bakes dbt_packages; deps still runs here so a development
# target without a rebuild (or a bind-mounted project) can compile.
uv run dbt deps --profiles-dir .
uv run dbt build --profiles-dir .

echo "==> asserting gold outputs"
"${PSQL[@]}" <<'SQL'
DO $$
DECLARE
  team_count integer;
  player_count integer;
  game_count integer;
  log_count integer;
  b2b_count integer;
  kawhi_games integer;
  gsw_lat numeric;
  gsw_lon numeric;
  curry_salary bigint;
  gsw_payroll bigint;
  contract_count integer;
  standings_count integer;
  gsw_rank integer;
  gsw_gb numeric;
  chi_streak text;
  chi_last_10 text;
  lac_standing text;
  schedule_count integer;
  scheduled_count integer;
  prediction_count integer;
  prediction_duplicate_count integer;
  feature_count integer;
  scheduled_feature_outcome_count integer;
  scorecard_count integer;
  injury_matched integer;
  scoring_count integer;
  foul_team_check text;
  flow_count integer;
  flow_max_lead integer;
  reddit_post_count integer;
  reddit_comment_count integer;
  reddit_comment_fk integer;
  reddit_documents integer;
  mention_team_names text;
  mention_curry integer;
  mention_surname_only integer;
  mention_alias text;
  flair_rows integer;
  flair_check text;
  mvp_check text;
  mvp_excluded integer;
  cup_log_type text;
  position_check text;
  upset_check text;
  value_check text;
  national_tv_check text;
  highlight_check text;
  back_to_back_check text;
  flow_check text;
  lead_time_check text;
  injury_status_check text;
  game_injury_check text;
BEGIN
  SELECT count(*) INTO team_count FROM gold.dim_teams;
  SELECT count(*) INTO player_count FROM gold.dim_players;
  SELECT count(*) INTO game_count FROM gold.fct_team_game_results;
  SELECT count(*) INTO log_count FROM gold.fct_player_game_logs;
  SELECT count(*) INTO b2b_count
  FROM gold.fct_player_game_logs
  WHERE is_back_to_back IS TRUE;
  SELECT career_games_played INTO kawhi_games
  FROM gold.dim_players
  WHERE player_id = '22222222-2222-4222-8222-222222222222';

  IF team_count < 3 THEN
    RAISE EXCEPTION 'expected >= 3 teams, got %', team_count;
  END IF;
  IF player_count < 2 THEN
    RAISE EXCEPTION 'expected >= 2 players, got %', player_count;
  END IF;
  IF game_count < 3 THEN
    RAISE EXCEPTION 'expected >= 3 games, got %', game_count;
  END IF;
  IF log_count < 5 THEN
    RAISE EXCEPTION 'expected >= 5 player game logs, got %', log_count;
  END IF;
  IF b2b_count < 1 THEN
    RAISE EXCEPTION 'expected >= 1 back-to-back game log, got %', b2b_count;
  END IF;
  IF kawhi_games IS DISTINCT FROM 5 THEN
    RAISE EXCEPTION 'expected Kawhi career_games_played=5, got %', kawhi_games;
  END IF;

  SELECT arena_latitude, arena_longitude INTO gsw_lat, gsw_lon
  FROM gold.dim_teams
  WHERE team_id = '7bf8726a-a852-452d-b81f-14839127c5fb';
  IF gsw_lat IS NULL OR gsw_lon IS NULL THEN
    RAISE EXCEPTION 'expected GSW arena_latitude/arena_longitude from team arena seed';
  END IF;

  SELECT current_season_salary INTO curry_salary
  FROM gold.dim_players
  WHERE player_id = '11111111-1111-4111-8111-111111111111';
  IF curry_salary IS DISTINCT FROM 50000000 THEN
    RAISE EXCEPTION 'expected Curry current_season_salary=50000000, got %', curry_salary;
  END IF;

  SELECT current_season_payroll INTO gsw_payroll
  FROM gold.dim_teams
  WHERE team_id = '7bf8726a-a852-452d-b81f-14839127c5fb';
  IF gsw_payroll IS DISTINCT FROM 51000000 THEN
    RAISE EXCEPTION 'expected GSW current_season_payroll=51000000, got %', gsw_payroll;
  END IF;

  SELECT count(*) INTO contract_count FROM gold.fct_player_contracts;
  IF contract_count < 4 THEN
    RAISE EXCEPTION 'expected >= 4 player contracts, got %', contract_count;
  END IF;

  SELECT count(*) INTO standings_count FROM gold.fct_standings;
  IF standings_count < 3 THEN
    RAISE EXCEPTION 'expected >= 3 standings rows, got %', standings_count;
  END IF;

  SELECT conference_rank, games_back INTO gsw_rank, gsw_gb
  FROM gold.fct_standings
  WHERE team_id = '7bf8726a-a852-452d-b81f-14839127c5fb'
    AND season = '2024-25'
    AND season_type = 'Regular Season';
  IF gsw_rank IS DISTINCT FROM 1 THEN
    RAISE EXCEPTION 'expected GSW conference_rank=1, got %', gsw_rank;
  END IF;
  IF gsw_gb IS DISTINCT FROM 0 THEN
    RAISE EXCEPTION 'expected GSW games_back=0, got %', gsw_gb;
  END IF;

  -- CHI has no form in source.standings and lost both Regular Season Finals.
  SELECT streak, last_10 INTO chi_streak, chi_last_10
  FROM gold.fct_standings
  WHERE team_id = 'a96f53b4-0f5c-4cb6-8b88-21ba05224cae'
    AND season = '2024-25'
    AND season_type = 'Regular Season';
  IF chi_streak IS DISTINCT FROM 'L2' OR chi_last_10 IS DISTINCT FROM '0-2' THEN
    RAISE EXCEPTION 'expected CHI streak=L2 last_10=0-2, got % %', chi_streak, chi_last_10;
  END IF;

  -- LAC has no source.standings row: 2-1 from its Regular Season Finals,
  -- ranked behind GSW's official 3-0.
  SELECT record_source || ' ' || wins || '-' || losses || ' ' || win_pct || ' #' ||
         conference_rank || ' div' || division_rank || ' ' || games_back::float8 || ' ' || streak || ' ' || last_10 || ' ' ||
         division || ' ' || coalesce(as_of_date::text, 'no-as-of')
  INTO lac_standing
  FROM gold.fct_standings
  WHERE team_id = 'a79dabb2-26c5-443c-bbb4-cabdd8db5958'
    AND season = '2024-25'
    AND season_type = 'Regular Season';
  IF lac_standing IS DISTINCT FROM 'games 2-1 0.667 #2 div2 1 W2 2-1 Pacific no-as-of' THEN
    RAISE EXCEPTION 'expected derived LAC standing, got %', lac_standing;
  END IF;

  SELECT count(*) INTO schedule_count FROM gold.fct_games_schedule;
  IF schedule_count < 4 THEN
    RAISE EXCEPTION 'expected >= 4 schedule rows, got %', schedule_count;
  END IF;

  -- LAC played at GSW on 10/22 (lost 110-120), then at CHI on 10/23. Only that
  -- side of that game is a back-to-back; the Cup final two months on is not.
  SELECT string_agg(
           game_date || ' ' ||
           CASE WHEN home_is_back_to_back THEN 'home' ELSE 'away' END || ' ' ||
           coalesce(away_last_night_opponent_abbreviation, home_last_night_opponent_abbreviation) || ' ' ||
           coalesce(away_last_night_was_home, home_last_night_was_home) || ' ' ||
           coalesce(away_last_night_score, home_last_night_score) || '-' ||
           coalesce(away_last_night_opponent_score, home_last_night_opponent_score),
           ' | ' ORDER BY game_date)
  INTO back_to_back_check
  FROM gold.fct_games_schedule
  WHERE home_is_back_to_back OR away_is_back_to_back;
  IF back_to_back_check IS DISTINCT FROM '2024-10-23 away GSW false 110-120' THEN
    RAISE EXCEPTION 'unexpected back-to-backs: %', back_to_back_check;
  END IF;

  SELECT count(*) INTO scheduled_count
  FROM gold.fct_games_schedule
  WHERE status = 'Scheduled';
  IF scheduled_count < 1 THEN
    RAISE EXCEPTION 'expected >= 1 Scheduled game, got %', scheduled_count;
  END IF;

  SELECT string_agg(game_date || ' ' || national_tv, ' | ' ORDER BY game_date)
  INTO national_tv_check
  FROM gold.fct_games_schedule
  WHERE national_tv IS NOT NULL;
  IF national_tv_check IS DISTINCT FROM '2024-10-27 ESPN, ABC' THEN
    RAISE EXCEPTION 'expected one nationally televised game, got %', national_tv_check;
  END IF;

  SELECT count(*) INTO prediction_count FROM gold.fct_game_predictions;
  IF prediction_count < 1 THEN
    RAISE EXCEPTION 'expected >= 1 prediction row, got %', prediction_count;
  END IF;

  SELECT count(*) INTO prediction_duplicate_count
  FROM (
    SELECT game_id, model_version
    FROM gold.fct_game_predictions
    GROUP BY game_id, model_version
    HAVING count(*) > 1
  ) duplicates;
  IF prediction_duplicate_count <> 0 THEN
    RAISE EXCEPTION 'expected one champion prediction per game, got % duplicate groups', prediction_duplicate_count;
  END IF;

  SELECT count(*) INTO feature_count FROM silver.int_game_features;
  IF feature_count < 4 THEN
    RAISE EXCEPTION 'expected >= 4 game feature rows, got %', feature_count;
  END IF;

  SELECT count(*) INTO scheduled_feature_outcome_count
  FROM silver.int_game_features
  WHERE game_id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd'
    AND home_won IS NOT NULL;
  IF scheduled_feature_outcome_count <> 0 THEN
    RAISE EXCEPTION 'expected scheduled game to have null home_won, got % rows', scheduled_feature_outcome_count;
  END IF;

  SELECT count(*) INTO scorecard_count FROM gold.fct_prediction_scorecard;
  IF scorecard_count < 1 THEN
    RAISE EXCEPTION 'expected >= 1 prediction scorecard row, got %', scorecard_count;
  END IF;

  SELECT count(*) INTO injury_matched
  FROM silver.int_player_injuries_matched
  WHERE match_method = 'external_id';
  IF injury_matched < 1 THEN
    RAISE EXCEPTION 'expected >= 1 matched injury row, got %', injury_matched;
  END IF;

  SELECT injury_status || ' ' || coalesce(injury_detail, '-') || ' notable=' || is_notable
  INTO injury_status_check
  FROM gold.fct_player_injuries
  WHERE player_id = '11111111-1111-4111-8111-111111111111';
  -- Curry has two Regular Season games, under the notable minimum of three.
  IF injury_status_check IS DISTINCT FROM 'Out Ankle notable=false' THEN
    RAISE EXCEPTION 'unexpected current injury parse: %', injury_status_check;
  END IF;

  -- 10/25 reads the 10/24 snapshot (both played); 10/27 finds none within the
  -- max age; 10/30 shows Curry out and not playing.
  SELECT string_agg(
           game_date || ' ' || side || ' ' || player_name || ' ' || injury_status ||
           ' played=' || coalesce(played::text, 'null') || ' notable=' || is_notable,
           ' | ' ORDER BY game_date, side, player_name)
  INTO game_injury_check
  FROM gold.fct_game_injuries;
  IF game_injury_check IS DISTINCT FROM
       '2024-10-25 away Stephen Curry Listed played=true notable=false'
       ' | 2024-10-25 home Kawhi Leonard Day To Day played=true notable=true'
       ' | 2024-10-30 home Stephen Curry Out played=false notable=false'
  THEN
    RAISE EXCEPTION 'unexpected game injuries: %', game_injury_check;
  END IF;

  SELECT string_agg(dim_teams.abbreviation, ',') INTO foul_team_check
  FROM gold.fct_play_by_play
  INNER JOIN gold.dim_teams USING (team_id)
  WHERE fct_play_by_play.game_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa'
    AND fct_play_by_play.event_type = 'foul';
  IF foul_team_check IS DISTINCT FROM 'GSW' THEN
    RAISE EXCEPTION 'expected the foul credited to the fouler''s team GSW, got %', foul_team_check;
  END IF;

  SELECT count(*) INTO scoring_count FROM gold.fct_play_by_play_scoring;
  IF scoring_count < 6 THEN
    RAISE EXCEPTION 'expected >= 6 scoring plays, got %', scoring_count;
  END IF;

  SELECT count(*), max(max_lead) INTO flow_count, flow_max_lead
  FROM gold.fct_game_flow;
  IF flow_count < 1 THEN
    RAISE EXCEPTION 'expected >= 1 game flow row, got %', flow_count;
  END IF;
  IF flow_max_lead IS NULL OR flow_max_lead < 1 THEN
    RAISE EXCEPTION 'expected game flow max_lead >= 1, got %', flow_max_lead;
  END IF;

  -- The game page's turning point and the /games notables read these columns,
  -- so every one is checked against answers worked out by hand from seed.sql.
  -- Margins are the winner's (half, q4); a dash is a period with no scoring.
  --   10/22: GSW trailed 2-5 in Q1 (LAC blew 3), then an 11-0 run; nothing
  --     was scored in Q2 or Q3, and a Q4 stretch reaches the 120-110 final
  --     with GSW up 10.
  --   10/23: CHI never led. Wire to wire, one tie, LAC's closing 4-0.
  --   10/25: GSW led by 12 in Q2 and LAC trailed 9 entering Q4. The 14-2 GSW
  --     run beats LAC's 11-0 by net margin.
  --   4/20: tied after Q3, four lead changes in OT; two 5-0 runs tie on margin
  --     and share, so the shorter LAC one wins.
  SELECT string_agg(
           game_date || ' ' || away_team_abbreviation || '@' || home_team_abbreviation ||
           ' blown=' || largest_lead_blown ||
           ' by=' || coalesce(blown_lead_team_abbreviation, '-') ||
           ' back=' || coalesce(comeback_team_abbreviation, '-') ||
           ' q=' || coalesce(blown_lead_period::text, '-') ||
           ' half=' || coalesce(winner_halftime_margin::text, '-') ||
           ' q4=' || coalesce(winner_margin_entering_fourth::text, '-') ||
           ' changes=' || lead_changes || ' ties=' || ties ||
           ' ot=' || overtime_periods || ' final=' || final_period ||
           ' w2w=' || is_wire_to_wire ||
           ' run=' || coalesce(biggest_run_label, '-') ||
           ' max=' || max_home_lead || '/' || max_away_lead,
           ' | ' ORDER BY game_date)
  INTO flow_check
  FROM gold.fct_game_flow;
  IF flow_check IS DISTINCT FROM
       '2024-10-22 LAC@GSW blown=3 by=LAC back=GSW q=1 half=- q4=- changes=0 ties=2 ot=0 final=4 w2w=false run=GSW 11-0 max=10/3'
       ' | 2024-10-23 LAC@CHI blown=0 by=- back=- q=- half=3 q4=- changes=0 ties=1 ot=0 final=4 w2w=true run=LAC 4-0 max=0/7'
       ' | 2024-10-25 GSW@LAC blown=12 by=GSW back=LAC q=2 half=-10 q4=-9 changes=2 ties=1 ot=0 final=4 w2w=false run=GSW 14-2 max=5/12'
       ' | 2025-04-20 LAC@GSW blown=2 by=LAC back=GSW q=4 half=- q4=0 changes=4 ties=2 ot=1 final=5 w2w=false run=LAC 5-0 max=3/2'
  THEN
    RAISE EXCEPTION 'unexpected game flow: %', flow_check;
  END IF;

  -- 10/25 seconds by state: tied 0:00-1:00, GSW ahead until LAC's first lead
  -- at 40:00, then LAC 1 min, GSW 1 min, tied 1 min, LAC the last 5.
  SELECT home_lead_seconds::int || '/' || away_lead_seconds::int || '/' || tied_seconds::int
         || '/' || game_elapsed_seconds::int
  INTO lead_time_check
  FROM gold.fct_game_flow
  WHERE game_id = 'cccccccc-cccc-4ccc-8ccc-cccccccccccc';
  IF lead_time_check IS DISTINCT FROM '360/2400/120/2880' THEN
    RAISE EXCEPTION 'unexpected 10/25 lead time (home/away/tied/total): %', lead_time_check;
  END IF;

  SELECT count(*) INTO reddit_post_count FROM gold.fct_reddit_posts;
  IF reddit_post_count < 1 THEN
    RAISE EXCEPTION 'expected >= 1 reddit post, got %', reddit_post_count;
  END IF;

  SELECT count(*) INTO reddit_comment_count FROM gold.fct_reddit_comments;
  IF reddit_comment_count < 2 THEN
    RAISE EXCEPTION 'expected >= 2 reddit comments, got %', reddit_comment_count;
  END IF;

  SELECT count(*) INTO reddit_comment_fk
  FROM gold.fct_reddit_comments comments
  JOIN gold.fct_reddit_posts posts ON posts.reddit_id = comments.post_reddit_id;
  IF reddit_comment_fk IS DISTINCT FROM reddit_comment_count THEN
    RAISE EXCEPTION 'expected every reddit comment to join a post, got % of %',
      reddit_comment_fk, reddit_comment_count;
  END IF;

  -- Removed bodies carry no entities and are dropped before matching, so the
  -- document count is posts + comments - 1.
  SELECT count(*) INTO reddit_documents FROM silver.int_reddit_documents;
  IF reddit_documents IS DISTINCT FROM reddit_post_count + reddit_comment_count - 1 THEN
    RAISE EXCEPTION 'expected removed comment bodies to be dropped, got % documents for % posts and % comments',
      reddit_documents, reddit_post_count, reddit_comment_count;
  END IF;

  -- 'Game Thread: Clippers at Warriors' names both teams by nickname.
  SELECT string_agg(DISTINCT entity_abbreviation, ',' ORDER BY entity_abbreviation)
  INTO mention_team_names
  FROM gold.fct_reddit_entity_mentions
  WHERE entity_type = 'team' AND document_reddit_id = 'abc123';
  IF mention_team_names IS DISTINCT FROM 'GSW,LAC' THEN
    RAISE EXCEPTION 'expected GSW,LAC team mentions on abc123, got %', mention_team_names;
  END IF;

  SELECT count(*) INTO mention_curry
  FROM gold.fct_reddit_entity_mentions
  WHERE entity_type = 'player'
    AND document_reddit_id = 'cmt003'
    AND match_method = 'full_name'
    AND entity_id = '11111111-1111-4111-8111-111111111111';
  IF mention_curry <> 1 THEN
    RAISE EXCEPTION 'expected one full_name Curry mention on cmt003, got %', mention_curry;
  END IF;

  -- 'Kawhi looks locked in' and 'Curry answered immediately' are first- and
  -- surname-only. Matching them would mean matching "Jordan" and "Bryant" too.
  SELECT count(*) INTO mention_surname_only
  FROM gold.fct_reddit_entity_mentions
  WHERE entity_type = 'player' AND document_reddit_id IN ('cmt001', 'cmt002');
  IF mention_surname_only <> 0 THEN
    RAISE EXCEPTION 'expected no player mention from a partial name, got %', mention_surname_only;
  END IF;

  -- 'gsw' resolves through the nba_team_aliases seed, not a nickname.
  SELECT match_method INTO mention_alias
  FROM gold.fct_reddit_entity_mentions
  WHERE entity_type = 'team'
    AND document_reddit_id = 'cmt005'
    AND entity_abbreviation = 'GSW';
  IF mention_alias IS DISTINCT FROM 'alias' THEN
    RAISE EXCEPTION 'expected GSW matched by alias on cmt005, got %', mention_alias;
  END IF;

  -- One row per distinct flair string, not per post or comment.
  SELECT count(*) INTO flair_rows FROM gold.fct_reddit_flair;
  IF flair_rows <> 7 THEN
    RAISE EXCEPTION 'expected 7 distinct flairs, got %', flair_rows;
  END IF;

  -- Every resolution path, including the one collision: a numeric variant makes
  -- a code a team badge, so :phi-N: is the 76ers while bare :phi: is Philippines.
  SELECT string_agg(
           author_flair || ' => ' || flair_scope || '/' ||
           coalesce(flair_team_abbreviation, '-') || '/' || flair_match_method,
           ' | ' ORDER BY author_flair COLLATE "C")
  INTO flair_check
  FROM gold.fct_reddit_flair;
  IF flair_check IS DISTINCT FROM
       ':chi-2: Bulls => team/CHI/emoji_code'
       ' | :gsw-1: Warriors => team/GSW/emoji_code'
       ' | :phi: Philippines => other/-/uncoded_emoji'
       ' | :sea-2: Supersonics => other/-/emoji_code'
       ' | Clippers => team/LAC/label'
       ' | [LAC] Chris Paul => team/LAC/bracket_abbreviation'
       ' | r/NBA => league/-/label'
  THEN
    RAISE EXCEPTION 'unexpected flair resolution: %', flair_check;
  END IF;

  -- Regular Season: Kawhi 3/3 LAC games, (20.32 + 25.56 + 30.48) / 3 = 25.45, and
  -- the 50-point Cup final is not in it. Curry averages 24.54 but missed 1 of 3
  -- GSW games: 1 - 0.25 * ((1/3 - 0.1) / 0.4)^2 = 0.915 -> 22.5.
  -- Playoffs: Curry 29.3 * 1.2 = 35.2 in a win, Kawhi 27.8 * 0.8 = 22.2 in a loss.
  SELECT string_agg(
           players.full_name || ' ' || scores.season_type || ' #' || scores.mvp_rank || ' ' ||
           scores.mvp_score || ' gp=' || scores.games_played || '/' || scores.team_games ||
           ' avail=' || scores.availability_multiplier,
           ' | ' ORDER BY scores.season_type DESC, scores.mvp_rank)
  INTO mvp_check
  FROM gold.fct_player_mvp_scores scores
  JOIN gold.dim_players players ON players.player_id = scores.player_id;
  IF mvp_check IS DISTINCT FROM
       'Kawhi Leonard Regular Season #1 25.5 gp=3/3 avail=1.000'
       ' | Stephen Curry Regular Season #2 22.5 gp=2/3 avail=0.915'
       ' | Stephen Curry Playoffs #1 35.2 gp=1/1 avail=1.000'
       ' | Kawhi Leonard Playoffs #2 22.2 gp=1/1 avail=1.000'
  THEN
    RAISE EXCEPTION 'unexpected MVP scores: %', mvp_check;
  END IF;

  SELECT count(*) INTO mvp_excluded
  FROM gold.fct_player_mvp_scores
  WHERE season_type NOT IN ('Regular Season', 'Playoffs');
  IF mvp_excluded <> 0 THEN
    RAISE EXCEPTION 'expected no play-in or Cup MVP rows, got %', mvp_excluded;
  END IF;

  SELECT season_type || ' ' || mvp_game_score INTO cup_log_type
  FROM gold.fct_player_game_logs
  WHERE player_id = '22222222-2222-4222-8222-222222222222'
    AND game_id = 'aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa';
  IF cup_log_type IS DISTINCT FROM 'Regular Season 20.3' THEN
    RAISE EXCEPTION 'expected Kawhi 10/22 log to be Regular Season 20.3, got %', cup_log_type;
  END IF;

  -- Kawhi is seeded with the old roster code F, Curry with the 1-5 sort key.
  SELECT string_agg(full_name || '=' || position, ', ' ORDER BY full_name)
  INTO position_check
  FROM gold.dim_players;
  IF position_check IS DISTINCT FROM 'Kawhi Leonard=Forward, Stephen Curry=Point Guard' THEN
    RAISE EXCEPTION 'unexpected player positions: %', position_check;
  END IF;

  -- 10/25 LAC (36.99%) is a bigger upset than 10/23 LAC (42.02%); the spreads
  -- row on 10/25 and the unplayed 10/27 line stay out.
  SELECT string_agg(
           game_date || ' ' || away_team_abbreviation || '@' || home_team_abbreviation ||
           ' books=' || bookmaker_count || ' dog=' || underdog_team_abbreviation ||
           ' +' || underdog_fair_moneyline || ' upset=' || is_upset ||
           ' rank=' || coalesce(upset_rank::text, '-') ||
           ' model=' || coalesce(model_called_upset::text, '-'),
           ' | ' ORDER BY game_date)
  INTO upset_check
  FROM gold.fct_game_upsets;
  IF upset_check IS DISTINCT FROM
       '2024-10-22 LAC@GSW books=2 dog=LAC +175 upset=false rank=- model=false'
       ' | 2024-10-23 LAC@CHI books=1 dog=LAC +138 upset=true rank=2 model=-'
       ' | 2024-10-25 GSW@LAC books=1 dog=LAC +170 upset=true rank=1 model=false'
  THEN
    RAISE EXCEPTION 'unexpected game upsets: %', upset_check;
  END IF;

  -- LAC at home on 10/25 for both models, the favorite GSW on the unplayed 10/27
  -- game. The priced side pays the vig, so ev is below model / market - 1. The
  -- seed is too short for the games gate, so nothing is a pick here.
  SELECT string_agg(
           game_date || ' ' || model_version || ' ' || value_team_abbreviation ||
           ' edge=' || round(edge_wp::numeric, 2) || ' ev=' || round(expected_value::numeric, 2) ||
           ' dog=' || is_market_underdog || ' fav=' || model_favors_underdog ||
           ' champ=' || is_champion || ' replay=' || is_backfilled ||
           ' pick=' || is_value_pick || ' won=' || coalesce(value_won::text, '-') ||
           ' profit=' || coalesce(round(unit_profit::numeric, 2)::text, '-'),
           ' | ' ORDER BY game_date, model_version)
  INTO value_check
  FROM gold.fct_game_value;
  IF value_check IS DISTINCT FROM
       '2024-10-25 elo-v0 LAC edge=0.10 ev=0.22 dog=true fav=false champ=true replay=false pick=false won=true profit=1.60'
       ' | 2024-10-25 elo-v1 LAC edge=0.18 ev=0.43 dog=true fav=true champ=false replay=true pick=false won=true profit=1.60'
       ' | 2024-10-27 elo-v0 GSW edge=0.04 ev=0.03 dog=false fav=false champ=true replay=false pick=false won=- profit=-'
  THEN
    RAISE EXCEPTION 'unexpected game value: %', value_check;
  END IF;

  -- Each game's lead highlight. The seed is too short for season highs or
  -- streaks, so most games fall back to their top performer; Kawhi's 50-point
  -- Cup final and the playoff game with two 30-point scorers do not.
  SELECT string_agg(
           game_date || ' ' || highlight_type || ' ' || headline ||
           ' featured=' || is_featured,
           ' | ' ORDER BY game_date)
  INTO highlight_check
  FROM gold.fct_daily_highlights
  WHERE game_rank = 1;
  IF highlight_check IS DISTINCT FROM
       '2024-10-22 top_performer Stephen Curry: 32 pts, 4 reb, 8 ast featured=true'
       ' | 2024-10-23 top_performer Kawhi Leonard: 24 pts, 7 reb, 4 ast featured=true'
       ' | 2024-10-25 top_performer Kawhi Leonard: 30 pts, 9 reb, 6 ast featured=true'
       ' | 2024-12-17 triple_double Kawhi Leonard triple-double: 50 pts, 10 reb, 10 ast featured=true'
       ' | 2025-04-20 scoring_duel Stephen Curry 35, Kawhi Leonard 30 featured=true'
  THEN
    RAISE EXCEPTION 'unexpected daily highlights: %', highlight_check;
  END IF;

  RAISE NOTICE 'dbt e2e assertions passed (teams=%, players=%, games=%, logs=%, b2b=%, standings=%, schedule=%, predictions=%, scoring=%, flow=%, reddit_posts=%, reddit_comments=%, reddit_documents=%)',
    team_count, player_count, game_count, log_count, b2b_count, standings_count,
    schedule_count, prediction_count, scoring_count, flow_count,
    reddit_post_count, reddit_comment_count, reddit_documents;
END $$;
SQL

echo "==> asserting team stat splits"
# GSW 10/22: 32 pts on 23 FGA, 1 ORB, 3 TOV, 4 FTA; LAC: 28 on 20, 2, 2, 6.
# Possessions average (26.76 + 22.64) / 2 = 24.70. 10/25 has no split, so it
# counts toward points per game only.
SPLITS="$("${PSQL[@]}" -Atc "
  SELECT string_agg(
    abbreviation || ' ' || split || ' g=' || games || '/' || games_with_possessions ||
    ' ortg=' || offensive_rating || ' drtg=' || defensive_rating ||
    ' net=' || net_rating || ' #' || net_rating_rank || '/' || team_count || ' ppg=' || points_per_game,
    ' | ' ORDER BY abbreviation)
  FROM gold.fct_team_stat_splits
  INNER JOIN gold.dim_teams USING (team_id)
  WHERE split = 'season'")"
if [ "$SPLITS" != "GSW season g=2/1 ortg=129.6 drtg=113.4 net=16.2 #1/2 ppg=30.5 | LAC season g=2/1 ortg=113.4 drtg=129.6 net=-16.2 #2/2 ppg=29.0" ]; then
  echo "unexpected team stat splits: $SPLITS" >&2
  exit 1
fi

echo "==> asserting nobody scores before they have enough games"
GATED="$("${PSQL[@]}" -Atc "SELECT sum(home_players_counted + away_players_counted) FROM gold.fct_game_injury_scores")"
if [ "$GATED" != "0" ]; then
  echo "expected no counted players with the default games gate, got: $GATED" >&2
  exit 1
fi

echo "==> asserting value picks with the games and book gates opened"
uv run dbt run --profiles-dir . --select fct_game_value fct_game_injury_scores \
  --vars '{value_min_team_games: 0, value_min_bookmakers: 1, injury_score_min_games: 1}'
PICKS="$("${PSQL[@]}" -Atc "
  SELECT string_agg(game_date || ' ' || model_version || ' rank=' || value_rank, ' | ' ORDER BY game_date, model_version)
  FROM gold.fct_game_value
  WHERE is_value_pick")"
if [ "$PICKS" != "2024-10-25 elo-v0 rank=1 | 2024-10-25 elo-v1 rank=1" ]; then
  echo "unexpected value picks: $PICKS" >&2
  exit 1
fi

echo "==> asserting injury scores with the games gate opened"
SCORES="$("${PSQL[@]}" -Atc "
  SELECT string_agg(
    game_date || ' home=' || round(home_injury_score::numeric, 2) || '/' || home_players_counted ||
    ' away=' || round(away_injury_score::numeric, 2) || '/' || away_players_counted ||
    ' diff=' || round(injury_score_diff::numeric, 2),
    ' | ' ORDER BY game_date)
  FROM gold.fct_game_injury_scores")"
if [ "$SCORES" != "2024-10-25 home=16.35/1 away=17.85/1 diff=-1.51 | 2024-10-30 home=24.30/1 away=0.00/0 diff=24.30" ]; then
  echo "unexpected injury scores: $SCORES" >&2
  exit 1
fi

echo "==> asserting a player out longer than the window stops counting"
uv run dbt run --profiles-dir . --select fct_game_injury_scores \
  --vars '{injury_score_min_games: 1, injury_score_recent_days: 4}'
LONG_ABSENCE="$("${PSQL[@]}" -Atc "
  SELECT round(home_injury_score::numeric, 2) || '/' || home_players_counted
  FROM gold.fct_game_injury_scores
  WHERE game_date = '2024-10-30'")"
if [ "$LONG_ABSENCE" != "0.00/0" ]; then
  echo "unexpected long absence score: $LONG_ABSENCE" >&2
  exit 1
fi
echo "==> asserting nobody trends before they have enough games"
TRENDS_GATED="$("${PSQL[@]}" -Atc "
  SELECT string_agg(full_name || ' ' || is_qualified || ' ' || coalesce(trend_direction, '-'), ' | ' ORDER BY full_name)
  FROM gold.fct_player_trends
  INNER JOIN gold.dim_players USING (player_id)")"
if [ "$TRENDS_GATED" != "Kawhi Leonard false - | Stephen Curry false -" ]; then
  echo "expected no trends with the default gates, got: $TRENDS_GATED" >&2
  exit 1
fi

echo "==> asserting trends with a one-game window"
# Kawhi's newest Regular Season game (30 pts, MVP 30.48) against 10/22 and 10/23
# (20.32, 25.56); the Cup final is not in it. Curry's 10/25 loss (18.48) against
# his 10/22 win (30.6). One game is too few to test for noise, so both read
# steady; the noise test itself is the dbt unit test on fct_player_trends.
uv run dbt run --profiles-dir . --select fct_player_trends \
  --vars '{trend_window_games: 1, trend_min_baseline_games: 1}'
TRENDS="$("${PSQL[@]}" -Atc "
  SELECT string_agg(
    full_name || ' ' || points_last_10 || '/' || points_baseline ||
    ' mvp=' || mvp_game_score_last_10 || '/' || mvp_game_score_baseline || ' ' || mvp_game_score_change ||
    ' ' || trend_direction || ' #' || trend_rank || ' g=' || window_games || '+' || baseline_games ||
    ' games=' || points_games::text,
    ' | ' ORDER BY trend_rank)
  FROM gold.fct_player_trends
  INNER JOIN gold.dim_players USING (player_id)")"
if [ "$TRENDS" != "Kawhi Leonard 30.0/26.0 mvp=30.5/22.9 7.5 steady #1 g=1+2 games={30.0} | Stephen Curry 29.0/32.0 mvp=18.5/30.6 -12.1 steady #2 g=1+1 games={29.0}" ]; then
  echo "unexpected player trends: $TRENDS" >&2
  exit 1
fi

echo "==> asserting a roster move is excused only when dated (docs/decisions/0012)"
# Curry's roster moves to CHI, a team he has not played for. Undated, it is a
# misfiled team and the test must fail; dated after his last game, a trade he
# has not played under yet, and it must pass. Restored afterwards.
TEAM_TEST=(uv run dbt test --profiles-dir . --select assert_player_team_matches_latest_game)
"${PSQL[@]}" -c "UPDATE source.players SET team_id = 'a96f53b4-0f5c-4cb6-8b88-21ba05224cae', team_changed_at = NULL WHERE player_id = '11111111-1111-4111-8111-111111111111'"
uv run dbt run --profiles-dir . --select stg_players dim_players
if "${TEAM_TEST[@]}"; then
  echo "expected assert_player_team_matches_latest_game to fail on an undated team change" >&2
  exit 1
fi
# Inside the grace period the same mismatch warns instead of failing
# (docs/decisions/0016). The seed's games are from 2024-25, so widen the grace
# to bring them inside it.
RECENT_VARS='{player_team_mismatch_grace_days: 100000}'
# Must pass: the mismatch is inside the widened grace.
uv run dbt test --profiles-dir . --select assert_player_team_matches_latest_game --vars "$RECENT_VARS"
uv run dbt test --profiles-dir . --select assert_player_team_matches_latest_game_recent --vars "$RECENT_VARS" --store-failures
RECENT="$("${PSQL[@]}" -Atc "SELECT count(*) FROM dbt_test__audit.assert_player_team_matches_latest_game_recent")"
if [[ "$RECENT" != "1" ]]; then
  echo "expected assert_player_team_matches_latest_game_recent to warn on one recent mismatch, got $RECENT" >&2
  exit 1
fi
"${PSQL[@]}" -c "UPDATE source.players SET team_changed_at = NOW() WHERE player_id = '11111111-1111-4111-8111-111111111111'"
uv run dbt run --profiles-dir . --select stg_players dim_players
"${TEAM_TEST[@]}"
"${PSQL[@]}" -c "UPDATE source.players SET team_id = '7bf8726a-a852-452d-b81f-14839127c5fb', team_changed_at = NULL WHERE player_id = '11111111-1111-4111-8111-111111111111'"
uv run dbt run --profiles-dir . --select stg_players dim_players

echo "==> asserting a misfiled foul warns but gold credits the fouler (docs/decisions/0019)"
# The seed's clear-path foul by Curry sits in LAC's column. The main build
# stored it as a warning; the in-database checks above confirm gold says GSW.
MISFILED="$("${PSQL[@]}" -Atc "SELECT count(*) FROM dbt_test__audit.assert_play_by_play_foul_team_matches_fouler")"
if [[ "$MISFILED" != "1" ]]; then
  echo "expected assert_play_by_play_foul_team_matches_fouler to warn on one misfiled foul, got $MISFILED" >&2
  exit 1
fi

echo "==> dbt e2e passed"
