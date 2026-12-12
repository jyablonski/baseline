-- Each team's box score for every Regular Season game this season, beside its
-- opponent's, with the possessions both ratings divide by. A game appears only
-- when both teams' player logs are in. Read by fct_team_stat_splits (totals per
-- split) and fct_team_rating_trends (per-game swings).
with player_game_logs as (
    select * from {{ ref('int_player_game_logs_enriched') }}
),

team_game_results as (
    select * from {{ ref('fct_team_game_results') }}
),

current_season as (
    select max(team_game_results.season) as season
    from team_game_results
    where team_game_results.season_type = 'Regular Season'
),

team_boxes as (
    select
        player_game_logs.game_id,
        player_game_logs.team_id,
        sum(player_game_logs.minutes) as minutes,
        sum(player_game_logs.points) as points,
        sum(player_game_logs.field_goals_made) as field_goals_made,
        sum(player_game_logs.field_goals_attempted) as field_goals_attempted,
        sum(player_game_logs.three_pointers_made) as three_pointers_made,
        sum(player_game_logs.three_pointers_attempted) as three_pointers_attempted,
        sum(player_game_logs.free_throws_attempted) as free_throws_attempted,
        sum(player_game_logs.offensive_rebounds) as offensive_rebounds,
        sum(player_game_logs.defensive_rebounds) as defensive_rebounds,
        sum(player_game_logs.assists) as assists,
        sum(player_game_logs.turnovers) as turnovers
    from player_game_logs
    inner join current_season
        on player_game_logs.season = current_season.season
    where player_game_logs.season_type = 'Regular Season'
    group by
        player_game_logs.game_id,
        player_game_logs.team_id
),

opponent_boxes as (
    select * from team_boxes
)

select
    team_boxes.*,
    team_game_results.season,
    team_game_results.game_date,
    case
        when team_boxes.team_id = team_game_results.home_team_id then 'home'
        else 'away'
    end as location,
    team_boxes.team_id = team_game_results.winning_team_id as is_win,
    opponent_boxes.points as opponent_points,
    opponent_boxes.field_goals_made as opponent_field_goals_made,
    opponent_boxes.field_goals_attempted as opponent_field_goals_attempted,
    opponent_boxes.three_pointers_made as opponent_three_pointers_made,
    opponent_boxes.offensive_rebounds as opponent_offensive_rebounds,
    opponent_boxes.defensive_rebounds as opponent_defensive_rebounds,
    opponent_boxes.turnovers as opponent_turnovers,
    -- Possessions averaged over both sides (FGA - ORB + TOV + 0.44 * FTA), so
    -- a team's offensive and defensive ratings share one denominator. Null
    -- when either box lacks the rebound split, which drops the game from
    -- every possession-based stat rather than skewing it.
    0.5 * (
        team_boxes.field_goals_attempted - team_boxes.offensive_rebounds
        + team_boxes.turnovers + 0.44 * team_boxes.free_throws_attempted
        + opponent_boxes.field_goals_attempted - opponent_boxes.offensive_rebounds
        + opponent_boxes.turnovers + 0.44 * opponent_boxes.free_throws_attempted
    ) as possessions,
    row_number() over (
        partition by team_boxes.team_id
        order by team_game_results.game_date desc, team_boxes.game_id desc
    ) as games_ago
from team_boxes
inner join opponent_boxes
    on
        team_boxes.game_id = opponent_boxes.game_id
        and team_boxes.team_id <> opponent_boxes.team_id
inner join team_game_results
    on team_boxes.game_id = team_game_results.game_id
