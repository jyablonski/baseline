-- Seeded gold mart rows for API/MCP integration tests (no dbt required).

TRUNCATE gold.fct_player_trends, gold.fct_team_rating_trends, gold.fct_team_stat_splits, gold.fct_game_flow, gold.fct_transaction_participants, gold.fct_transactions, gold.fct_game_upsets, gold.fct_game_injuries, gold.fct_player_injuries, gold.fct_daily_highlights, gold.fct_prediction_results, gold.fct_prediction_scorecard, gold.fct_game_odds, gold.fct_game_predictions,
         gold.fct_standings, gold.fct_player_mvp_scores, gold.fct_player_season_stats, gold.fct_player_game_logs,
         gold.fct_team_game_results, gold.fct_games_schedule, gold.dim_players, gold.dim_teams
         RESTART IDENTITY CASCADE;

INSERT INTO gold.dim_teams (
    team_id, abbreviation, team_name, city, nickname, conference, division,
    arena_name, arena_latitude, arena_longitude,
    primary_color, alternate_color,
    current_contract_season, current_season_payroll, current_remaining_guaranteed
) VALUES
    ('7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', 'San Francisco', 'Warriors', 'West', 'Pacific',
     'Chase Center', 37.76806, -122.38750, '#1D428A', '#FFC72C', '2024-25', 51000000, NULL),
    ('a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', 'Los Angeles', 'Clippers', 'West', 'Pacific',
     'Intuit Dome', 33.94510, -118.34310, '#C8102E', '#1D428A', NULL, NULL, NULL),
    ('a96f53b4-0f5c-4cb6-8b88-21ba05224cae', 'CHI', 'Chicago Bulls', 'Chicago', 'Bulls', 'East', 'Central',
     'United Center', 41.88056, -87.67417, '#CE1141', '#000000', NULL, NULL, NULL);

INSERT INTO gold.dim_players (
    player_id, first_name, last_name, full_name, full_name_ascii, is_active, position, height, weight,
    birth_date, team_id, from_year, to_year, career_games_played, first_game_date,
    last_game_date, first_season, last_season, seasons_played, career_ppg, career_rpg, career_apg,
    current_contract_season, current_contract_team_id, current_season_salary,
    current_remaining_guaranteed
) VALUES
    ('00000000-0000-4000-8000-000000000102', 'Kawhi', 'Leonard', 'Kawhi Leonard', 'Kawhi Leonard', TRUE, 'F', '6-7', 225,
     '1991-06-29', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 2011, 2025, 3, '2024-10-22', '2024-10-25', '2024-25', '2024-25', 1, 27.3, 8.0, 5.0,
     '2024-25', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 45000000, NULL),
    ('00000000-0000-4000-8000-000000000101', 'Stephen', 'Curry', 'Stephen Curry', 'Stephen Curry', TRUE, 'G', '6-2', 185,
     '1988-03-14', '7bf8726a-a852-452d-b81f-14839127c5fb', 2009, 2025, 2, '2024-10-22', '2024-10-25', '2024-25', '2024-25', 1, 30.5, 4.5, 7.5,
     '2024-25', '7bf8726a-a852-452d-b81f-14839127c5fb', 50000000, 101000000);

INSERT INTO gold.fct_team_game_results (
    game_id, season, season_type, game_date, arena, arena_city, arena_state, score_margin,
    home_team_id, home_team_abbreviation, home_team_name, home_score,
    away_team_id, away_team_abbreviation, away_team_name, away_score,
    winning_team_id, winner_location
) VALUES
    ('00000000-0000-4000-8000-000000000201', '2024-25', 'Regular Season', '2024-10-22',
     'Chase Center', 'San Francisco', 'CA', 10,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', 120,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', 110,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'home'),
    ('00000000-0000-4000-8000-000000000202', '2024-25', 'Regular Season', '2024-10-23',
     'United Center', 'Chicago', 'IL', 7,
     'a96f53b4-0f5c-4cb6-8b88-21ba05224cae', 'CHI', 'Chicago Bulls', 105,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', 112,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'away'),
    ('00000000-0000-4000-8000-000000000203', '2024-25', 'Regular Season', '2024-10-25',
     'Crypto.com Arena', 'Los Angeles', 'CA', 3,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', 118,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', 115,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'home');

INSERT INTO gold.fct_player_game_logs (
    player_id, game_id, team_id, game_date, season, matchup, location, opponent_abbreviation,
    result, minutes, points, rebounds, assists, steals, blocks, turnovers,
    field_goals_made, field_goals_attempted, field_goal_pct,
    three_pointers_made, three_pointers_attempted, three_point_pct,
    free_throws_made, free_throws_attempted, free_throw_pct, plus_minus,
    season_type, mvp_box_score, mvp_game_score,
    is_back_to_back, season_game_number, career_game_number,
    player_name, team_abbreviation, team_name
) VALUES
    ('00000000-0000-4000-8000-000000000102', '00000000-0000-4000-8000-000000000201', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', '2024-10-22', '2024-25', 'LAC @ GSW', 'away', 'GSW',
     'L', 36.0, 28, 8, 5, 2, 1, 2, 10, 20, 0.500, 2, 5, 0.400, 6, 6, 1.000, -8, 'Regular Season', 25.4, 20.3,
     FALSE, 1, 1, 'Kawhi Leonard', 'LAC', 'LA Clippers'),
    ('00000000-0000-4000-8000-000000000102', '00000000-0000-4000-8000-000000000202', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', '2024-10-23', '2024-25', 'LAC @ CHI', 'away', 'CHI',
     'W', 34.0, 24, 7, 4, 1, 1, 1, 9, 18, 0.500, 1, 4, 0.250, 5, 5, 1.000, 6, 'Regular Season', 21.3, 25.6,
     TRUE, 2, 2, 'Kawhi Leonard', 'LAC', 'LA Clippers'),
    ('00000000-0000-4000-8000-000000000102', '00000000-0000-4000-8000-000000000203', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', '2024-10-25', '2024-25', 'LAC vs. GSW', 'home', 'GSW',
     'W', 38.0, 30, 9, 6, 2, 0, 3, 11, 22, 0.500, 3, 7, 0.429, 5, 6, 0.833, 4, 'Regular Season', 25.4, 30.5,
     FALSE, 3, 3, 'Kawhi Leonard', 'LAC', 'LA Clippers'),
    ('00000000-0000-4000-8000-000000000101', '00000000-0000-4000-8000-000000000201', '7bf8726a-a852-452d-b81f-14839127c5fb', '2024-10-22', '2024-25', 'GSW vs. LAC', 'home', 'LAC',
     'W', 35.0, 32, 4, 8, 1, 0, 3, 11, 23, 0.478, 6, 12, 0.500, 4, 4, 1.000, 10, 'Regular Season', 25.5, 30.6,
     FALSE, 1, 1, 'Stephen Curry', 'GSW', 'Golden State Warriors'),
    ('00000000-0000-4000-8000-000000000101', '00000000-0000-4000-8000-000000000203', '7bf8726a-a852-452d-b81f-14839127c5fb', '2024-10-25', '2024-25', 'GSW @ LAC', 'away', 'LAC',
     'L', 37.0, 29, 5, 7, 2, 0, 2, 10, 24, 0.417, 5, 13, 0.385, 4, 4, 1.000, -3, 'Regular Season', 23.1, 18.5,
     FALSE, 2, 2, 'Stephen Curry', 'GSW', 'Golden State Warriors');

INSERT INTO gold.fct_player_season_stats (
    player_id, season, games_played, first_game_date, last_game_date, ppg, rpg, apg
) VALUES
    ('00000000-0000-4000-8000-000000000102', '2024-25', 3, '2024-10-22', '2024-10-25', 27.3, 8.0, 5.0),
    ('00000000-0000-4000-8000-000000000101', '2024-25', 2, '2024-10-22', '2024-10-25', 30.5, 4.5, 7.5);

-- Same numbers the dbt e2e derives: Curry missed one of three GSW games.
INSERT INTO gold.fct_player_mvp_scores (
    player_id, season, season_type, team_id, games_played, team_games, wins, losses,
    win_pct, games_missed_pct, avg_box_score, avg_game_score, availability_multiplier,
    mvp_score, mvp_rank
) VALUES
    ('00000000-0000-4000-8000-000000000102', '2024-25', 'Regular Season', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958',
     3, 3, 2, 1, 0.667, 0.000, 24.0, 25.5, 1.000, 25.5, 1),
    ('00000000-0000-4000-8000-000000000101', '2024-25', 'Regular Season', '7bf8726a-a852-452d-b81f-14839127c5fb',
     2, 3, 1, 1, 0.500, 0.333, 24.3, 24.5, 0.915, 22.5, 2),
    ('00000000-0000-4000-8000-000000000101', '2024-25', 'Playoffs', '7bf8726a-a852-452d-b81f-14839127c5fb',
     1, 1, 1, 0, 1.000, 0.000, 29.3, 35.2, 1.000, 35.2, 1);

INSERT INTO gold.fct_games_schedule (
    game_id, season, season_type, game_date, status, arena, arena_city, arena_state,
    home_team_id, home_team_abbreviation, home_team_name, home_score,
    away_team_id, away_team_abbreviation, away_team_name, away_score, national_tv
) VALUES
    ('00000000-0000-4000-8000-000000000204', '2024-25', 'Regular Season', CURRENT_DATE + 14, 'Scheduled',
     'Chase Center', 'San Francisco', 'CA',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', NULL,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', NULL, 'ESPN, ABC'),
    ('00000000-0000-4000-8000-000000000205', '2024-25', 'Regular Season', CURRENT_DATE + 15, 'Scheduled',
     'Intuit Dome', 'Inglewood', 'CA',
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', NULL,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', NULL, NULL),
    -- Two of the Finals above, so a single-game read covers a played game too.
    ('00000000-0000-4000-8000-000000000201', '2024-25', 'Regular Season', '2024-10-22', 'Final',
     'Chase Center', 'San Francisco', 'CA',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', 120,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', 110, NULL),
    ('00000000-0000-4000-8000-000000000203', '2024-25', 'Regular Season', '2024-10-25', 'Final',
     'Crypto.com Arena', 'Los Angeles', 'CA',
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', 118,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', 115, NULL);

-- The rematch the next night puts both teams on a back-to-back. Last night is
-- not Final yet, so its scores are still null.
UPDATE gold.fct_games_schedule
SET
    home_is_back_to_back = TRUE,
    home_last_night_opponent_abbreviation = 'GSW',
    home_last_night_was_home = FALSE,
    away_is_back_to_back = TRUE,
    away_last_night_opponent_abbreviation = 'LAC',
    away_last_night_was_home = TRUE
WHERE game_id = '00000000-0000-4000-8000-000000000205';

-- 10/22 has a lead highlight and a runner-up for the same game; 10/23 is the
-- newest day, so it is what an undated request returns.
INSERT INTO gold.fct_daily_highlights (
    highlight_id, game_date, season, season_type, game_id, highlight_type, subject_type,
    player_id, player_name, team_id, team_abbreviation,
    home_team_abbreviation, away_team_abbreviation, home_score, away_score,
    headline, detail, stat_name, stat_value, base_weight, magnitude, importance, score,
    game_rank, day_rank, is_featured
) VALUES
    ('hl-1022-lead', '2024-10-22', '2024-25', 'Regular Season', '00000000-0000-4000-8000-000000000201',
     'big_scoring_night', 'player', '00000000-0000-4000-8000-000000000101', 'Stephen Curry',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'GSW', 'LAC', 120, 110,
     'Stephen Curry scores 42', '42 pts, 4 reb, 8 ast. GSW 120, LAC 110.', 'points', 42, 6, 0.1, 0.9, 12.54,
     1, 1, TRUE),
    ('hl-1022-second', '2024-10-22', '2024-25', 'Regular Season', '00000000-0000-4000-8000-000000000201',
     'top_performer', 'player', '00000000-0000-4000-8000-000000000101', 'Stephen Curry',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'GSW', 'LAC', 120, 110,
     'Stephen Curry: 42 pts, 4 reb, 8 ast', 'GSW 120, LAC 110.', 'game score', 38.2, 1, 0.955, 0.9, 3.71,
     2, NULL, FALSE),
    ('hl-1023-lead', '2024-10-23', '2024-25', 'Regular Season', '00000000-0000-4000-8000-000000000202',
     'overtime', 'game', NULL, NULL, NULL, NULL, 'CHI', 'LAC', 105, 112,
     'Clippers beat Bulls in overtime', 'LAC 112, CHI 105.', 'overtime periods', 1, 5, 0, 0, 5.00,
     1, 1, TRUE);

-- GAME_SCHEDULE carries a champion prediction and two books; the second
-- scheduled game carries neither, so the schedule must render it with nulls.
INSERT INTO gold.fct_game_predictions (
    game_id, as_of, model_name, model_version, home_team_id, away_team_id,
    model_wp, away_wp, market_wp, breakdown, game_date, season, season_type, game_status, scraped_at
) VALUES
    ('00000000-0000-4000-8000-000000000204', CURRENT_DATE - 1, 'elo', 'elo-v0',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958',
     0.6, 0.4, 0.62,
     '{"points_per_logit": 8.0, "parts": [{"key": "strength", "points": 2.0}, {"key": "home_court", "points": 1.24}], "settings": {"home_court_points": 1.24, "home_games": 120, "home_win_rate": 0.53}}',
     CURRENT_DATE + 14, '2024-25', 'Regular Season', 'Scheduled', CURRENT_DATE - 1);

INSERT INTO gold.fct_game_odds (
    odds_event_id, commence_time, home_team_name, away_team_name, game_id, bookmaker, market,
    home_price, away_price, home_implied_wp, away_implied_wp, home_market_wp, away_market_wp,
    spread_home, scraped_at
) VALUES
    ('evt-204', CURRENT_DATE + 14, 'Golden State Warriors', 'LA Clippers',
     '00000000-0000-4000-8000-000000000204', 'draftkings', 'h2h',
     -150, 130, 0.6, 0.4347826, 0.58, 0.42, NULL, CURRENT_DATE - 1),
    ('evt-204', CURRENT_DATE + 14, 'Golden State Warriors', 'LA Clippers',
     '00000000-0000-4000-8000-000000000204', 'fanduel', 'h2h',
     -150, 130, 0.6, 0.4347826, 0.58, 0.42, NULL, CURRENT_DATE - 1),
    ('evt-204', CURRENT_DATE + 14, 'Golden State Warriors', 'LA Clippers',
     '00000000-0000-4000-8000-000000000204', 'draftkings', 'spreads',
     -110, -110, 0.5238095, 0.5238095, 0.5, 0.5, -3.5, CURRENT_DATE - 1),
    ('evt-204', CURRENT_DATE + 14, 'Golden State Warriors', 'LA Clippers',
     '00000000-0000-4000-8000-000000000204', 'fanduel', 'spreads',
     -110, -110, 0.5238095, 0.5238095, 0.5, 0.5, -4.5, CURRENT_DATE - 1),
    ('evt-unmatched', CURRENT_DATE + 14, 'Nowhere Team', 'Other Team',
     NULL, 'draftkings', 'h2h',
     100, -120, 0.5, 0.5454545, 0.48, 0.52, NULL, CURRENT_DATE - 1);

INSERT INTO gold.fct_prediction_scorecard (
    season, model_name, model_version, n, logloss, brier, accuracy, home_always_accuracy,
    calibration_error, market_n, market_logloss, market_brier
) VALUES
    ('2024-25', 'elo', 'elo-v0', 1200, 0.65, 0.23, 0.64, 0.55, 0.03, 900, 0.62, 0.21),
    ('2024-25', 'logit', 'logit-v1', 1200, 0.64, 0.225, 0.655, 0.55, 0.025, 900, 0.62, 0.21),
    ('2023-24', 'elo', 'elo-v0', 1230, 0.66, 0.235, 0.63, 0.54, 0.04, NULL, NULL, NULL);

-- Two graded games for the live model, a shadow model that missed one, and an
-- older season that the live reads must leave out.
INSERT INTO gold.fct_prediction_results (
    game_id, model_name, model_version, model_wp, market_wp, season, game_date,
    home_team_abbreviation, away_team_abbreviation, home_won
) VALUES
    ('00000000-0000-4000-8000-000000000201', 'elo', 'elo-v0', 0.65, 0.6, '2024-25', '2024-10-22', 'GSW', 'LAC', TRUE),
    ('00000000-0000-4000-8000-000000000201', 'logit', 'logit-v1', 0.72, 0.6, '2024-25', '2024-10-22', 'GSW', 'LAC', TRUE),
    ('00000000-0000-4000-8000-000000000203', 'elo', 'elo-v0', 0.35, NULL, '2024-25', '2024-10-25', 'LAC', 'GSW', FALSE),
    ('00000000-0000-4000-8000-000000000202', 'elo', 'elo-v0', 0.55, NULL, '2023-24', '2024-04-01', 'CHI', 'GSW', TRUE);

INSERT INTO gold.fct_standings (
    team_id, abbreviation, team_name, season, season_type, as_of_date,
    conference, division, conference_rank, division_rank,
    wins, losses, win_pct, games_back, streak, last_10, record_source
) VALUES
    ('7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Golden State Warriors', '2024-25', 'Regular Season', '2025-04-13',
     'West', 'Pacific', 1, 1, 50, 32, 0.610, 0, 'W5', '8-2', 'official'),
    ('a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'LA Clippers', '2024-25', 'Regular Season', '2025-04-13',
     'West', 'Pacific', 2, 2, 48, 33, 0.593, 1.5, 'L1', '6-4', 'official'),
    ('a96f53b4-0f5c-4cb6-8b88-21ba05224cae', 'CHI', 'Chicago Bulls', '2024-25', 'Regular Season', '2025-04-13',
     'East', 'Central', 5, 2, 45, 37, 0.549, 4, 'W2', '5-5', 'official');

-- Curry is out and notable; Kawhi is a doubt. GAME_ONE (Final) has Kawhi
-- listed out and not playing; the upcoming GAME_SCHEDULE has Curry out.
INSERT INTO gold.fct_player_injuries (
    player_id, team_id, team_abbreviation, player_name, update_date, description,
    injury_status, injury_detail, is_notable
) VALUES
    ('00000000-0000-4000-8000-000000000101', '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'Stephen Curry',
     CURRENT_DATE - 1, 'Out (Ankle) - Left ankle sprain', 'Out', 'Ankle', TRUE),
    ('00000000-0000-4000-8000-000000000102', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 'Kawhi Leonard',
     CURRENT_DATE - 2, 'Day To Day (Knee) - Soreness', 'Day To Day', 'Knee', TRUE);

INSERT INTO gold.fct_game_injuries (
    game_id, game_date, season, team_id, side, player_id, player_name, injury_status,
    injury_detail, description, update_date, snapshot_date, is_notable, is_key, played
) VALUES
    ('00000000-0000-4000-8000-000000000201', '2024-10-22', '2024-25', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'away',
     '00000000-0000-4000-8000-000000000102', 'Kawhi Leonard', 'Out', 'Knee', 'Out (Knee) - Soreness',
     '2024-10-21', '2024-10-22', TRUE, TRUE, FALSE),
    ('00000000-0000-4000-8000-000000000204', CURRENT_DATE + 14, '2024-25', '7bf8726a-a852-452d-b81f-14839127c5fb', 'home',
     '00000000-0000-4000-8000-000000000101', 'Stephen Curry', 'Out', 'Ankle', 'Out (Ankle) - Left ankle sprain',
     CURRENT_DATE - 1, CURRENT_DATE, TRUE, TRUE, NULL),
    ('00000000-0000-4000-8000-000000000204', CURRENT_DATE + 14, '2024-25', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'away',
     '00000000-0000-4000-8000-000000000102', 'Kawhi Leonard', 'Day To Day', 'Knee', 'Day To Day (Knee) - Soreness',
     CURRENT_DATE - 2, CURRENT_DATE, TRUE, TRUE, NULL);

-- GAME_THREE: LAC came back from 15 down in Q3 and won in overtime, the
-- closest finish. GAME_ONE: GSW came back from 8. GAME_TWO: wire to wire, with
-- no play-by-play, so its lead changes are unknown rather than 0.
INSERT INTO gold.fct_game_flow (
    game_id, season, game_date,
    home_team_id, home_team_abbreviation, home_score,
    away_team_id, away_team_abbreviation, away_score,
    winning_team_id, winning_team_abbreviation, scoring_play_count,
    max_home_lead, max_away_lead, lead_changes, ties, final_period, overtime_periods,
    went_to_overtime, largest_lead_blown, blown_lead_team_abbreviation, comeback_team_abbreviation,
    blown_lead_period, winner_margin_entering_fourth, is_wire_to_wire
) VALUES
    ('00000000-0000-4000-8000-000000000201', '2024-25', '2024-10-22',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 120,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 110,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 140,
     14, 8, 4, 2, 4, 0, FALSE, 8, 'LAC', 'GSW', 2, 6, FALSE),
    ('00000000-0000-4000-8000-000000000202', '2024-25', '2024-10-23',
     'a96f53b4-0f5c-4cb6-8b88-21ba05224cae', 'CHI', 105,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 112,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', NULL,
     0, 0, 0, 0, 4, 0, FALSE, 0, NULL, NULL, NULL, NULL, TRUE),
    ('00000000-0000-4000-8000-000000000203', '2024-25', '2024-10-25',
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 118,
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 115,
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', 160,
     6, 15, 12, 5, 5, 1, TRUE, 15, 'GSW', 'LAC', 3, -4, FALSE);

-- GAME_ONE: GSW won at 30%, a line the model disagreed with. GAME_THREE: LAC
-- won at 42% with the model on GSW. GAME_TWO: the favourite won.
INSERT INTO gold.fct_game_upsets (
    game_id, season, season_type, game_date,
    home_team_id, home_team_abbreviation, away_team_id, away_team_abbreviation,
    home_score, away_score, winning_team_id, winner_location,
    favorite_team_id, underdog_team_id, underdog_team_abbreviation,
    home_market_wp, away_market_wp, underdog_market_wp, winner_market_wp,
    underdog_fair_moneyline, bookmaker_count, is_upset, upset_magnitude,
    model_version, model_home_wp, model_winner_wp, upset_rank, model_called_upset
) VALUES
    ('00000000-0000-4000-8000-000000000201', '2024-25', 'Regular Season', '2024-10-22',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC',
     120, 110, '7bf8726a-a852-452d-b81f-14839127c5fb', 'home',
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW',
     0.30, 0.70, 0.30, 0.30, 233, 6, TRUE, 1.204, 'elo-v1', 0.55, 0.55, 1, TRUE),
    ('00000000-0000-4000-8000-000000000202', '2024-25', 'Regular Season', '2024-10-23',
     'a96f53b4-0f5c-4cb6-8b88-21ba05224cae', 'CHI', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC',
     105, 112, 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'away',
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'a96f53b4-0f5c-4cb6-8b88-21ba05224cae', 'CHI',
     0.30, 0.70, 0.30, 0.70, 233, 6, FALSE, 0.357, 'elo-v1', 0.35, 0.65, NULL, FALSE),
    ('00000000-0000-4000-8000-000000000203', '2024-25', 'Regular Season', '2024-10-25',
     'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW',
     118, 115, 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'home',
     '7bf8726a-a852-452d-b81f-14839127c5fb', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC',
     0.42, 0.58, 0.42, 0.42, 138, 5, TRUE, 0.868, 'elo-v1', 0.40, 0.40, 2, FALSE);

-- A trade naming one player Baseline matched (Curry) and one it could not, and
-- an older GSW signing.
INSERT INTO gold.fct_transactions (
    transaction_key, transaction_date, season, description, team_count, player_count, source_url
) VALUES
    ('tx-trade', '2025-07-06', '2025-26',
     'The Golden State Warriors traded Stephen Curry and Unmatched Prospect to the LA Clippers.',
     2, 2, 'https://www.basketball-reference.com/leagues/NBA_2026_transactions.html'),
    ('tx-signing', '2025-07-01', '2025-26',
     'The Golden State Warriors signed Stephen Curry to a contract extension.',
     1, 1, 'https://www.basketball-reference.com/leagues/NBA_2026_transactions.html');

INSERT INTO gold.fct_transaction_participants (
    transaction_key, transaction_date, season, participant_type, direction, bref_slug,
    display_name, player_id, team_id, team_abbreviation, player_name, match_method
) VALUES
    ('tx-trade', '2025-07-06', '2025-26', 'team', 'from', 'GSW', 'Golden State Warriors',
     NULL, '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', NULL, 'external_id'),
    ('tx-trade', '2025-07-06', '2025-26', 'team', 'to', 'LAC', 'LA Clippers',
     NULL, 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 'LAC', NULL, 'external_id'),
    ('tx-trade', '2025-07-06', '2025-26', 'player', 'none', 'curryst01', 'Stephen Curry',
     '00000000-0000-4000-8000-000000000101', NULL, NULL, 'Stephen Curry', 'external_id'),
    ('tx-trade', '2025-07-06', '2025-26', 'player', 'none', 'prospun01', 'Unmatched Prospect',
     NULL, NULL, NULL, NULL, 'unmatched'),
    ('tx-signing', '2025-07-01', '2025-26', 'team', 'none', 'GSW', 'Golden State Warriors',
     NULL, '7bf8726a-a852-452d-b81f-14839127c5fb', 'GSW', NULL, 'external_id'),
    ('tx-signing', '2025-07-01', '2025-26', 'player', 'none', 'curryst01', 'Stephen Curry',
     '00000000-0000-4000-8000-000000000101', NULL, NULL, 'Stephen Curry', 'external_id');

-- Curry qualifies and is trending up; Kawhi has a row but too few games, so
-- neither route serves him.
INSERT INTO gold.fct_player_trends (
    player_id, season, team_id, games_played, window_games, baseline_games, window_start_date, window_end_date,
    points_last_10, points_baseline, points_season, points_change, rebounds_last_10, rebounds_baseline, rebounds_season, rebounds_change, assists_last_10, assists_baseline, assists_season, assists_change, steals_last_10, steals_baseline, steals_season, steals_change, blocks_last_10, blocks_baseline, blocks_season, blocks_change, three_pointers_made_last_10, three_pointers_made_baseline, three_pointers_made_season, three_pointers_made_change, turnovers_last_10, turnovers_baseline, turnovers_season, turnovers_change, minutes_last_10, minutes_baseline, minutes_season, minutes_change, plus_minus_last_10, plus_minus_baseline, plus_minus_season, plus_minus_change, game_score_last_10, game_score_baseline, game_score_season, game_score_change, mvp_game_score_last_10, mvp_game_score_baseline, mvp_game_score_season, mvp_game_score_change, true_shooting_pct_last_10, true_shooting_pct_baseline, true_shooting_pct_season, true_shooting_pct_change,
    is_qualified, trend_direction, trend_rank
) VALUES
    ('00000000-0000-4000-8000-000000000101', '2024-25', '7bf8726a-a852-452d-b81f-14839127c5fb', 16, 10, 6, '2024-11-20', '2025-01-08',
     31.2, 26.0, 29.1, 5.2, 4.6, 4.8, 4.7, -0.2, 6.4, 6.1, 6.3, 0.3, 1.1, 1.0, 1.1, 0.1, 0.3, 0.4, 0.3, -0.1, 5.4, 4.2, 5.0, 1.2, 2.9, 3.1, 3.0, -0.2, 34.1, 33.0, 33.7, 1.1, 6.3, 1.2, 4.4, 5.1, 24.8, 20.1, 23.0, 4.7, 28.1, 22.6, 26.0, 5.5, 0.641, 0.592, 0.623, 0.049,
     TRUE, 'up', 1),
    ('00000000-0000-4000-8000-000000000102', '2024-25', 'a79dabb2-26c5-443c-bbb4-cabdd8db5958', 3, 3, 0, '2024-10-22', '2024-10-25',
     24.0, NULL, 24.0, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL,
     FALSE, NULL, NULL);

-- Curry's noise test and sparklines: MVP game score and points beat his swings,
-- rebounds do not.
UPDATE gold.fct_player_trends SET
    last_10_rank = 1,
    mvp_game_score_z = 2.84, mvp_game_score_changed = TRUE,
    mvp_game_score_games = '{24.1,30.2,22.0,31.5,27.4,33.0,25.8,29.9,26.6,30.5}',
    points_z = 2.31, points_changed = TRUE,
    points_games = '{28,35,26,33,30,36,27,32,29,36}',
    rebounds_z = -0.4, rebounds_changed = FALSE,
    true_shooting_pct_games = '{0.61,0.66,NULL,0.70,0.62,0.68,0.64,0.65,0.63,0.66}'
WHERE player_id = '00000000-0000-4000-8000-000000000101';


-- GSW qualifies and changed; LAC has too few earlier games.
INSERT INTO gold.fct_team_rating_trends (
    team_id, season, last_10_games, baseline_games,
    offensive_rating_baseline, offensive_rating_change, offensive_rating_z, offensive_rating_changed,
    defensive_rating_baseline, defensive_rating_change, defensive_rating_z, defensive_rating_changed,
    net_rating_baseline, net_rating_change, net_rating_z, net_rating_changed,
    is_qualified, has_changed
) VALUES
    ('7bf8726a-a852-452d-b81f-14839127c5fb', '2024-25', 10, 12, 118.2, -10.1, -2.4, TRUE, 110.4, 2.1, 0.5, FALSE, 7.8, -12.2, -2.1, TRUE, TRUE, TRUE),
    ('a79dabb2-26c5-443c-bbb4-cabdd8db5958', '2024-25', 10, 3, 109.0, 1.0, 0.2, FALSE, 111.0, 0.5, 0.1, FALSE, -2.0, 0.5, 0.1, FALSE, FALSE, FALSE);

-- GSW and LAC splits; GSW also has last_10 with null possession stats, as if
-- those games predate the rebound split.
INSERT INTO gold.fct_team_stat_splits (
    team_id, season, split, games, wins, losses, games_with_possessions, team_count,
    offensive_rating, offensive_rating_rank, defensive_rating, defensive_rating_rank, net_rating, net_rating_rank, pace, pace_rank, points_per_game, points_per_game_rank, opponent_points_per_game, opponent_points_per_game_rank, effective_fg_pct, effective_fg_pct_rank, opponent_effective_fg_pct, opponent_effective_fg_pct_rank, three_pointers_made_per_game, three_pointers_made_per_game_rank, three_point_pct, three_point_pct_rank, three_point_attempt_rate, three_point_attempt_rate_rank, free_throw_rate, free_throw_rate_rank, offensive_rebound_pct, offensive_rebound_pct_rank, defensive_rebound_pct, defensive_rebound_pct_rank, turnover_pct, turnover_pct_rank, opponent_turnover_pct, opponent_turnover_pct_rank, assist_rate, assist_rate_rank
) VALUES
    ('7bf8726a-a852-452d-b81f-14839127c5fb', '2024-25', 'season', 2, 1, 1, 1, 2, 129.6, 1, 113.4, 1, 16.2, 1, 98.5, 1, 30.5, 1, 28.0, 1, 0.563, 1, 0.525, 1, 5.5, 1, 0.44, 1, 0.532, 1, 0.17, 1, 0.25, 1, 0.75, 1, 0.121, 2, 0.081, 2, 0.714, 1),
    ('a79dabb2-26c5-443c-bbb4-cabdd8db5958', '2024-25', 'season', 2, 1, 1, 1, 2, 113.4, 2, 129.6, 2, -16.2, 2, 98.5, 1, 29.0, 2, 30.5, 2, 0.525, 2, 0.563, 2, 2.5, 2, 0.417, 2, 0.286, 2, 0.286, 1, 0.25, 1, 0.75, 1, 0.081, 1, 0.121, 1, 0.333, 2),
    ('7bf8726a-a852-452d-b81f-14839127c5fb', '2024-25', 'last_10', 2, 1, 1, 0, 2, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 30.5, 1, 28.0, 1, 0.563, 1, 0.525, 1, 5.5, 1, 0.44, 1, 0.532, 1, 0.17, 1, NULL, NULL, NULL, NULL, NULL, NULL, NULL, NULL, 0.714, 1);
