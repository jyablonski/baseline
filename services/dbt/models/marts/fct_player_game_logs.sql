-- Basketball-Reference gives a player who sat a box-score row (Did Not Play, Did
-- Not Dress) or only a name in the Inactive line, which is not scraped. The
-- second kind is added here from the injury report, so a missed game shows
-- either way. An inactive player who is not on the report still has no row.
with box_score_logs as (
    select * from {{ ref('int_player_game_logs_enriched') }}
),

injuries as (
    select * from {{ ref('fct_game_injuries') }}
),

schedule as (
    select * from {{ ref('fct_games_schedule') }}
),

players as (
    select * from {{ ref('stg_players') }}
),

teams as (
    select * from {{ ref('stg_teams') }}
),

-- Until a team's box score is in, a listed player may turn out to have played.
loaded_boxes as (
    select distinct
        box_score_logs.game_id,
        box_score_logs.team_id
    from box_score_logs
),

-- By date rather than game: a report can still list a traded player under his
-- old team on a night he played for the new one.
missed_games as (
    select
        injuries.player_id,
        injuries.game_id,
        injuries.team_id,
        injuries.side
    from injuries
    inner join loaded_boxes
        on
            injuries.game_id = loaded_boxes.game_id
            and injuries.team_id = loaded_boxes.team_id
    left join box_score_logs
        on
            injuries.player_id = box_score_logs.player_id
            and injuries.game_date = box_score_logs.game_date
    where
        injuries.played is false
        and box_score_logs.player_id is null
),

player_game_logs as (
    select
        box_score_logs.player_id,
        box_score_logs.game_id,
        box_score_logs.team_id,
        box_score_logs.game_date,
        box_score_logs.season,
        box_score_logs.season_type,
        box_score_logs.matchup,
        box_score_logs.location,
        box_score_logs.opponent_abbreviation,
        box_score_logs.result,
        box_score_logs.minutes,
        box_score_logs.points,
        box_score_logs.rebounds,
        box_score_logs.offensive_rebounds,
        box_score_logs.defensive_rebounds,
        box_score_logs.assists,
        box_score_logs.steals,
        box_score_logs.blocks,
        box_score_logs.turnovers,
        box_score_logs.field_goals_made,
        box_score_logs.field_goals_attempted,
        box_score_logs.field_goal_pct,
        box_score_logs.three_pointers_made,
        box_score_logs.three_pointers_attempted,
        box_score_logs.three_point_pct,
        box_score_logs.free_throws_made,
        box_score_logs.free_throws_attempted,
        box_score_logs.free_throw_pct,
        box_score_logs.personal_fouls,
        box_score_logs.plus_minus,
        box_score_logs.mvp_box_score,
        box_score_logs.mvp_game_score,
        box_score_logs.season_game_number,
        box_score_logs.career_game_number,
        true as in_box_score
    from box_score_logs
    union all
    select
        missed_games.player_id,
        missed_games.game_id,
        missed_games.team_id,
        schedule.game_date,
        schedule.season,
        schedule.season_type,
        case
            when missed_games.side = 'home'
                then schedule.home_team_abbreviation || ' vs. ' || schedule.away_team_abbreviation
            else schedule.away_team_abbreviation || ' @ ' || schedule.home_team_abbreviation
        end as matchup,
        missed_games.side as location,
        case
            when missed_games.side = 'home' then schedule.away_team_abbreviation
            else schedule.home_team_abbreviation
        end as opponent_abbreviation,
        case
            when (missed_games.side = 'home') = (schedule.home_score > schedule.away_score) then 'W'
            else 'L'
        end as result,
        null as minutes,
        null as points,
        null as rebounds,
        null as offensive_rebounds,
        null as defensive_rebounds,
        null as assists,
        null as steals,
        null as blocks,
        null as turnovers,
        null as field_goals_made,
        null as field_goals_attempted,
        null as field_goal_pct,
        null as three_pointers_made,
        null as three_pointers_attempted,
        null as three_point_pct,
        null as free_throws_made,
        null as free_throws_attempted,
        null as free_throw_pct,
        null as personal_fouls,
        null as plus_minus,
        null as mvp_box_score,
        null as mvp_game_score,
        null as season_game_number,
        null as career_game_number,
        false as in_box_score
    from missed_games
    inner join schedule
        on missed_games.game_id = schedule.game_id
)

select
    player_game_logs.player_id,
    player_game_logs.game_id,
    player_game_logs.team_id,
    player_game_logs.game_date,
    player_game_logs.season,
    player_game_logs.season_type,
    player_game_logs.matchup,
    player_game_logs.location,
    player_game_logs.opponent_abbreviation,
    player_game_logs.result,
    player_game_logs.minutes,
    player_game_logs.points,
    player_game_logs.rebounds,
    player_game_logs.offensive_rebounds,
    player_game_logs.defensive_rebounds,
    player_game_logs.assists,
    player_game_logs.steals,
    player_game_logs.blocks,
    player_game_logs.turnovers,
    player_game_logs.field_goals_made,
    player_game_logs.field_goals_attempted,
    player_game_logs.field_goal_pct,
    player_game_logs.three_pointers_made,
    player_game_logs.three_pointers_attempted,
    player_game_logs.three_point_pct,
    player_game_logs.free_throws_made,
    player_game_logs.free_throws_attempted,
    player_game_logs.free_throw_pct,
    player_game_logs.personal_fouls,
    player_game_logs.plus_minus,
    round(player_game_logs.mvp_box_score, 1) as mvp_box_score,
    round(player_game_logs.mvp_game_score, 1) as mvp_game_score,
    -- The team's back-to-back, so one still counts when he sat the first night.
    coalesce(
        case
            when player_game_logs.team_id = schedule.home_team_id then schedule.home_is_back_to_back
            when player_game_logs.team_id = schedule.away_team_id then schedule.away_is_back_to_back
        end,
        false
    ) as is_back_to_back,
    player_game_logs.season_game_number,
    player_game_logs.career_game_number,
    player_game_logs.in_box_score,
    -- Why he sat, from that morning's report; a listed player who played has none.
    case when coalesce(player_game_logs.minutes, 0) = 0 then injuries.injury_status end as injury_status,
    case when coalesce(player_game_logs.minutes, 0) = 0 then injuries.injury_detail end as injury_detail,
    players.full_name as player_name,
    teams.abbreviation as team_abbreviation,
    teams.team_name
from player_game_logs
left join players
    on player_game_logs.player_id = players.player_id
left join teams
    on player_game_logs.team_id = teams.team_id
left join schedule
    on player_game_logs.game_id = schedule.game_id
left join injuries
    on
        player_game_logs.game_id = injuries.game_id
        and player_game_logs.player_id = injuries.player_id
