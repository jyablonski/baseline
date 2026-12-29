{% macro player_team_mismatches() %}
-- Active players whose team on dim_players is not the team of their latest
-- game, unless a roster scrape moved them after it (docs/decisions/0012).
-- on_team_since is the first game of their current run with that latest team,
-- which is how long Basketball-Reference's box scores have disagreed with its
-- roster page (docs/decisions/0016).
with players as (
    select * from {{ ref('dim_players') }}
    where is_active
),

staged_players as (
    select * from {{ ref('stg_players') }}
),

player_game_logs as (
    select * from {{ ref('fct_player_game_logs') }}
    -- An injury report can still list a traded player under his old team.
    where in_box_score
),

-- A team run is a stretch of consecutive games for one team: a new run starts
-- whenever the team differs from the game before.
team_run_starts as (
    select
        player_game_logs.player_id,
        player_game_logs.game_id,
        player_game_logs.game_date,
        player_game_logs.team_id,
        player_game_logs.team_abbreviation,
        row_number() over (
            partition by player_game_logs.player_id
            order by player_game_logs.game_date desc, player_game_logs.game_id desc
        ) as recency_rank,
        case
            when player_game_logs.team_id is distinct from lag(player_game_logs.team_id) over (
                partition by player_game_logs.player_id
                order by player_game_logs.game_date, player_game_logs.game_id
            ) then 1
            else 0
        end as starts_team_run
    from player_game_logs
),

team_runs as (
    select
        team_run_starts.*,
        sum(team_run_starts.starts_team_run) over (
            partition by team_run_starts.player_id
            order by team_run_starts.game_date, team_run_starts.game_id
        ) as team_run_number
    from team_run_starts
),

latest_game_logs as (
    select * from team_runs
    where recency_rank = 1
),

current_team_runs as (
    select
        team_runs.player_id,
        min(team_runs.game_date) as on_team_since
    from team_runs
    inner join latest_game_logs
        on
            team_runs.player_id = latest_game_logs.player_id
            and team_runs.team_run_number = latest_game_logs.team_run_number
    group by team_runs.player_id
)

select
    players.player_id,
    players.full_name,
    players.team_id,
    staged_players.team_changed_at,
    latest_game_logs.team_id as latest_game_team_id,
    latest_game_logs.team_abbreviation as latest_game_team,
    latest_game_logs.game_id as latest_game_id,
    latest_game_logs.game_date as latest_game_date,
    current_team_runs.on_team_since
from players
inner join latest_game_logs
    on players.player_id = latest_game_logs.player_id
inner join staged_players
    on players.player_id = staged_players.player_id
inner join current_team_runs
    on players.player_id = current_team_runs.player_id
where
    players.team_id is distinct from latest_game_logs.team_id
    -- A move dated the same day as the game does not excuse it: the 12:00 UTC
    -- refresh scrapes rosters before that day's games, so he played for the old
    -- team after the roster had moved him.
    and (
        staged_players.team_changed_at is null
        or staged_players.team_changed_at::date <= latest_game_logs.game_date
    )
{% endmacro %}
