-- An active player's team must be the team of his latest game, unless a roster
-- scrape moved him there since. The roster page lists players by
-- dim_players.team_id, so a wrong team drops a player from his roster. Two
-- known causes: play-by-play once credited a fouler with the fouled team's
-- column (the player lands on his last opponent), and a player waived and
-- re-signed elsewhere can keep the team that waived him.
--
-- The exemption is the roster scrape's own dated move (team_changed_at), not
-- the transactions log (docs/decisions/0012). Basketball-Reference's box scores
-- also pick up a trade days before its roster pages, so a mismatch fails only
-- once the player has been with his latest team for
-- player_team_mismatch_grace_days; until then
-- assert_player_team_matches_latest_game_recent warns (docs/decisions/0016).
with mismatches as (
    {{ player_team_mismatches() }}
)

select * from mismatches
where mismatches.on_team_since <= current_date - {{ var('player_team_mismatch_grace_days') }}
