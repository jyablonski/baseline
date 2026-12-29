-- Box-score rows must preserve staging grain (one row per player/game); games
-- added from the injury report are extra.
with stg_counts as (
    select count(*) as row_count from {{ ref('stg_player_game_logs') }}
),

fct_counts as (
    select count(*) as row_count from {{ ref('fct_player_game_logs') }}
    where in_box_score
)

select 1 as failure
from stg_counts
cross join fct_counts
where stg_counts.row_count != fct_counts.row_count
