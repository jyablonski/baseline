# 0011: An injury-report team that disagrees with the roster is a warning

**Status:** Accepted. **Decided:** 2026-12-04.

## Context

`assert_injury_team_matches_roster` checks that an active player's team on the Basketball-Reference injury report is his team on `dim_players`, which only the roster scrape sets ([0009](0009-active-means-on-a-roster.md)). The two pages do not update together. On 2026-12-04 the injury report had Dejounte Murray and Jalen Green on each other's teams relative to their rosters. That was apparently a NOP–PHX trade that reached the injury report before the rosters and the transactions log. The test returned those two rows and failed the daily `dbt build`. A failed build skips the ML stage, so predictions went stale for a day over data that would correct itself on the next scrape.

## Decision

The test runs with `severity: warn`. A mismatch still shows in the dbt output but no longer fails the build.

## Consequences

- A trade or signing that one page reports first no longer blocks gold or predictions.
- A real bug that files players under the wrong team also only warns. It has to be caught in the build log, or by `assert_player_team_matches_latest_game`, which still fails the build.
- If a mismatch still shows a day or two after a trade, look into it: by then both pages should agree.
