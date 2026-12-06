# 0012: A player whose roster team disagrees with his latest game fails dbt only in bulk

**Status:** Superseded by [0013](0013-roster-moves-are-dated.md). **Decided:** 2026-12-05. Refines the last consequence of [0011](0011-injury-roster-mismatch-warns.md).

## Context

`assert_player_team_matches_latest_game` checks that an active player's team on `dim_players` (set only by the roster scrape, [0009](0009-active-means-on-a-roster.md)) is the team of his latest game, unless a transaction since that game names him and his new team. It was added for bugs that moved many players at once: play-by-play filing a fouler under his opponent, and waived players drifting back to the team that still paid them.

On 2026-12-05 it failed every daily `dbt build` over two rows: Dejounte Murray and Jalen Green, traded between NOP and PHX on 2026-12-03. The rosters had moved them, but Basketball-Reference's transactions page lists that trade with every name and link missing ("The traded to the for ."), so no transaction names either player. Seven of the season's 888 entries look like this, some of them weeks old, so they are not reliably filled in. Nothing exempts such a player until he plays for his new team, and Murray had not played since 2026-11-11. A failed test skips every model downstream of `dim_players`, `fct_player_game_logs` and `fct_transaction_participants`, so gold and predictions went stale over a correct roster.

## Decision

The test warns from 1 row and fails the build only above 10 (`warn_if='>0'`, `error_if='>10'`).

## Consequences

- A trade Basketball-Reference publishes without links shows as a warning in the dbt output until its players play for their new teams, rather than blocking gold.
- A bug that files players under the wrong team in bulk still fails the build, which is the backstop [0011](0011-injury-roster-mismatch-warns.md) relies on. One that misfiles 10 or fewer players only warns.
- A warning that names the same player for more than a week or two, with no link-less trade to explain it, is worth looking into.
