-- Flags fouls whose scraped team, the column Basketball-Reference filed them
-- in after the scraper's flip, is not the fouler's box-score team.
-- fct_play_by_play already takes a foul's team from the box score, so gold is
-- right either way; this watches the scraper's guess, which gold still falls
-- back on for a fouler with no box-score row (docs/decisions/0019).
--
-- Warn, not error: a row here is BRef filing a foul type in an unexpected
-- column, not bad gold. Don't add foul types to the scraper's flip lists to
-- silence it. store_failures keeps the rows in dbt_test__audit, since a later
-- re-scrape can change them and the log only has a count.
{{ config(severity='warn', store_failures=true) }}

with play_by_play as (
    select * from {{ ref('int_play_by_play_events') }}
    where
        event_type = 'foul'
        and player_id is not null
        and team_id is not null
),

player_game_logs as (
    select * from {{ ref('stg_player_game_logs') }}
)

select
    play_by_play.game_id,
    play_by_play.action_number,
    play_by_play.player_id,
    play_by_play.foul_kind,
    play_by_play.team_id,
    player_game_logs.team_id as fouler_team_id
from play_by_play
inner join player_game_logs
    on
        play_by_play.game_id = player_game_logs.game_id
        and play_by_play.player_id = player_game_logs.player_id
where play_by_play.team_id <> player_game_logs.team_id
