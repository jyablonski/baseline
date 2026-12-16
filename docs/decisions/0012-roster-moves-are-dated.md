# 0012: A roster move is dated, and that date, not the transactions log, excuses a team mismatch

**Status:** Accepted; partly superseded by [0016](0016-player-team-mismatch-grace.md) (an undated mismatch warns for a week before failing). **Decided:** 2026-12-06. Builds on [0009](0009-active-means-on-a-roster.md).

## Context

`assert_player_team_matches_latest_game` checks that an active player's team on `dim_players` (set only by the roster scrape, [0009](0009-active-means-on-a-roster.md)) is the team of his latest game. A player traded or signed since that game was exempted only when the Basketball-Reference transactions log named him and his new team. That log is not reliable: the 2026-12-03 NOP–PHX trade of Dejounte Murray and Jalen Green is listed as "The traded to the for .", with every name missing, and Murray had not played since 2026-11-11. The test failed the daily `dbt build` on 2026-12-05 and 2026-12-06, skipping everything downstream of `dim_players` over a correct roster. Raising the failure threshold was considered and rejected: it would also let a handful of genuinely misfiled players through as warnings.

## Decision

- `source.players.team_changed_at` records when a roster scrape last moved a player from one team to another (`ensure_player(..., from_roster=True)`). Filling an empty team or re-listing the same team does not set it.
- The test exempts a player whose `team_changed_at` falls on a later date than his latest game (the roster scrape runs at 12:00 UTC, before that day's games), and no longer reads the transactions log. It fails the build on any other mismatch.
- Migration `0032` stamps active players who already differed from their latest box score with the migration time, since those moves can only have come from the roster scrape.

## Consequences

- A trade or signing no longer fails dbt however the transactions page writes it up, or however long the player sits before his first game for the new team.
- A team written by anything other than a roster move has no date and still fails the build from one row, so the bugs the test was written for (play-by-play fouls, waived players drifting back) are still caught.
- A roster scrape that itself files a player under the wrong team is exempted until his next game, then fails.
