{% set window_games = var('trend_window_games') %}
{% set baseline_games = var('trend_baseline_games') %}
{% set min_baseline_games = var('trend_min_baseline_games') %}
{% set noise_z = var('trend_noise_z') %}

{% set ratings = ['offensive_rating', 'defensive_rating', 'net_rating'] %}

-- Each team's ratings over its newest trend_window_games Regular Season games
-- against the up to trend_baseline_games before them ("earlier games" in the
-- product): the player trends' windows and noise test (docs/decisions 0007,
-- 0008), applied to teams (0014). The last-10 ratings themselves are
-- fct_team_stat_splits' last_10 split, over the same games.
--
-- Ratings are points over possessions for the whole window, as the splits are;
-- the per-game ratings only measure how much a team swings from night to night.
with team_game_boxes as (
    select * from {{ ref('int_team_game_boxes') }}
),

team_games as (
    select
        team_game_boxes.team_id,
        team_game_boxes.season,
        team_game_boxes.points,
        team_game_boxes.opponent_points,
        team_game_boxes.possessions,
        100.0 * team_game_boxes.points / nullif(team_game_boxes.possessions, 0)
            as offensive_rating,
        100.0 * team_game_boxes.opponent_points / nullif(team_game_boxes.possessions, 0)
            as defensive_rating,
        100.0 * (team_game_boxes.points - team_game_boxes.opponent_points)
        / nullif(team_game_boxes.possessions, 0) as net_rating,
        case
            when team_game_boxes.games_ago <= {{ window_games }} then 'last_10'
            else 'baseline'
        end as game_window
    from team_game_boxes
    where team_game_boxes.games_ago <= {{ window_games + baseline_games }}
),

-- A window's games are only those with possessions, the ones a rating can use.
team_windows as (
    select
        team_games.team_id,
        team_games.season,
        {%- for window in ['last_10', 'baseline'] %}
            {%- set in_window = "filter (where team_games.game_window = '" ~ window ~ "')" %}
        count(team_games.possessions) {{ in_window }} as {{ window }}_games,
        100.0 * sum(team_games.points) filter (where team_games.game_window = '{{ window }}' and team_games.possessions is not null)
        / nullif(sum(team_games.possessions) {{ in_window }}, 0) as offensive_rating_{{ window }},
        100.0 * sum(team_games.opponent_points) filter (where team_games.game_window = '{{ window }}' and team_games.possessions is not null)
        / nullif(sum(team_games.possessions) {{ in_window }}, 0) as defensive_rating_{{ window }},
            {%- set last_window = loop.last %}
            {%- for rating in ratings %}
        var_samp(team_games.{{ rating }}) {{ in_window }} as {{ rating }}_var_{{ window }}{{ ',' if not (last_window and loop.last) }}
            {%- endfor %}
        {%- endfor %}
    from team_games
    group by
        team_games.team_id,
        team_games.season
),

net_windows as (
    select
        team_windows.*,
        team_windows.offensive_rating_last_10 - team_windows.defensive_rating_last_10 as net_rating_last_10,
        team_windows.offensive_rating_baseline - team_windows.defensive_rating_baseline as net_rating_baseline,
        team_windows.last_10_games >= {{ window_games }}
        and team_windows.baseline_games >= {{ min_baseline_games }} as is_qualified
    from team_windows
),

-- z is null when either window has fewer than two games or neither varies: no
-- test, so no change.
scored as (
    select
        net_windows.*,
        {%- for rating in ratings %}
        (net_windows.{{ rating }}_last_10 - net_windows.{{ rating }}_baseline) / nullif(
            sqrt(
                net_windows.{{ rating }}_var_last_10 / nullif(net_windows.last_10_games, 0)
                + net_windows.{{ rating }}_var_baseline / nullif(net_windows.baseline_games, 0)
            ),
            0
        ) as {{ rating }}_z{{ ',' if not loop.last }}
        {%- endfor %}
    from net_windows
),

tested as (
    select
        scored.*,
        {%- for rating in ratings %}
        coalesce(abs(scored.{{ rating }}_z) >= {{ noise_z }}, false) as {{ rating }}_changed{{ ',' if not loop.last }}
        {%- endfor %}
    from scored
)

select
    tested.team_id,
    tested.season,
    tested.last_10_games,
    tested.baseline_games,
    {%- for rating in ratings %}
    round(tested.{{ rating }}_baseline::numeric, 1) as {{ rating }}_baseline,
    round((tested.{{ rating }}_last_10 - tested.{{ rating }}_baseline)::numeric, 1) as {{ rating }}_change,
    round(tested.{{ rating }}_z::numeric, 2) as {{ rating }}_z,
    tested.{{ rating }}_changed,
    {%- endfor %}
    tested.is_qualified,
    -- Any of the three: a better offense and a worse defense can cancel in net.
    tested.is_qualified
    and (
        {%- for rating in ratings %}
        {{ 'or ' if not loop.first }}tested.{{ rating }}_changed
        {%- endfor %}
    ) as has_changed
from tested
