-- Materialized rather than a view: two partitioned window functions feeding
-- four marts (dim_players, fct_player_game_logs, fct_player_season_stats,
-- fct_player_mvp_scores), so a view re-sorted every game log once per mart.
with game_logs as (
    select * from {{ ref('stg_player_game_logs') }}
),

games as (
    select * from {{ ref('stg_games') }}
),

-- MVP box score: Hollinger's Game Score with the terms the logs can feed. The
-- logs carry total rebounds and no fouls, so rebounds take a single 0.4 weight
-- (his 0.7 ORB / 0.3 DRB blended at the league's ~1:3 split) and the foul term
-- is dropped. A log with no minutes is a DNP and scores null, not zero.
with_box_score as (
    select
        game_logs.*,
        games.season_type,
        case
            when coalesce(game_logs.minutes, 0) > 0
                then
                    coalesce(game_logs.points, 0)
                    + 0.4 * coalesce(game_logs.field_goals_made, 0)
                    - 0.7 * coalesce(game_logs.field_goals_attempted, 0)
                    - 0.4 * (
                        coalesce(game_logs.free_throws_attempted, 0)
                        - coalesce(game_logs.free_throws_made, 0)
                    )
                    + 0.4 * coalesce(game_logs.rebounds, 0)
                    + coalesce(game_logs.steals, 0)
                    + 0.7 * coalesce(game_logs.assists, 0)
                    + 0.7 * coalesce(game_logs.blocks, 0)
                    - coalesce(game_logs.turnovers, 0)
        end as mvp_box_score
    from game_logs
    left join games
        on game_logs.game_id = games.game_id
)

select
    with_box_score.*,
    -- A win scales the box score up by mvp_win_weight and a loss scales it down.
    -- abs() keeps a win ahead of a loss when the box score itself is negative.
    with_box_score.mvp_box_score
    + case with_box_score.result
        when 'W' then 1
        when 'L' then -1
        else 0
    end * {{ var('mvp_win_weight') }} * abs(with_box_score.mvp_box_score) as mvp_game_score,
    row_number() over (
        partition by with_box_score.player_id, with_box_score.season
        order by with_box_score.game_date
    ) as season_game_number,
    row_number() over (
        partition by with_box_score.player_id
        order by with_box_score.game_date
    ) as career_game_number
from with_box_score
