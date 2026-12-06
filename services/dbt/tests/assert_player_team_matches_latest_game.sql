-- An active player's team must be the team of his latest game, unless a roster
-- scrape moved him there since. The roster page lists players by
-- dim_players.team_id, so a wrong team drops a player from his roster. Two
-- known causes: play-by-play once credited a fouler with the fouled team's
-- column (the player lands on his last opponent), and a player waived and
-- re-signed elsewhere can keep the team that waived him.
--
-- The exemption is the roster scrape's own dated move (team_changed_at), not
-- the transactions log: Basketball-Reference sometimes publishes a trade with
-- every name missing ("The  traded  to the  for ."), and a player can sit out
-- weeks before his first game for the new team (docs/decisions/0012). A team
-- written by anything but a roster move carries no date and still fails.
with players as (
    select * from {{ ref('dim_players') }}
    where is_active
),

staged_players as (
    select * from {{ ref('stg_players') }}
),

player_game_logs as (
    select * from {{ ref('fct_player_game_logs') }}
),

ranked_game_logs as (
    select
        player_game_logs.player_id,
        player_game_logs.game_id,
        player_game_logs.game_date,
        player_game_logs.team_id,
        player_game_logs.team_abbreviation,
        row_number() over (
            partition by player_game_logs.player_id
            order by player_game_logs.game_date desc, player_game_logs.game_id desc
        ) as recency_rank
    from player_game_logs
),

latest_game_logs as (
    select * from ranked_game_logs
    where recency_rank = 1
)

select
    players.player_id,
    players.full_name,
    players.team_id,
    staged_players.team_changed_at,
    latest_game_logs.team_id as latest_game_team_id,
    latest_game_logs.team_abbreviation as latest_game_team,
    latest_game_logs.game_id as latest_game_id,
    latest_game_logs.game_date as latest_game_date
from players
inner join latest_game_logs
    on players.player_id = latest_game_logs.player_id
inner join staged_players
    on players.player_id = staged_players.player_id
where
    players.team_id is distinct from latest_game_logs.team_id
    -- A move dated the same day as the game does not excuse it: the 12:00 UTC
    -- refresh scrapes rosters before that day's games, so he played for the old
    -- team after the roster had moved him.
    and (
        staged_players.team_changed_at is null
        or staged_players.team_changed_at::date <= latest_game_logs.game_date
    )
