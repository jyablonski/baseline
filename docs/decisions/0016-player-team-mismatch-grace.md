# 0016: A player's team mismatch warns for a week before it fails dbt

**Status:** Accepted. **Decided:** 2026-12-15. Supersedes [0012](0012-roster-moves-are-dated.md) where it says any undated mismatch fails the build; the dated roster move still excuses one.

## Context

0012 covered a roster page that moves a player before he plays for his new team. The reverse happened on 2026-12-13: Trey Murphy III and Jordan Poole (NOP to BKN) and Michael Porter Jr. and Terance Mann (BKN to NOP) played for their new teams on 12-13 and 12-14, while Basketball-Reference's roster tables still listed all four on their old teams on 12-15 and 12-16, and its transactions page did not list the trade. The roster scrape was right about the page, so no move was dated, and `assert_player_team_matches_latest_game` failed the daily build from 2026-12-14. A failed build skips the ml stage, so predictions went stale for a lag that clears on its own.

A plain warning was considered and rejected: a player filed under the wrong team by our own code would then never block the build.

## Decision

- A mismatch is aged by `on_team_since`, the first game of the player's current run with his latest team.
- Inside `player_team_mismatch_grace_days` (7, in `dbt_project.yml`) it warns, as `assert_player_team_matches_latest_game_recent`. From then on it fails, as `assert_player_team_matches_latest_game`. Both read one shared query (macro `player_team_mismatches`), so every mismatch is in exactly one of them.
- A dated roster move after the player's latest game still excuses a mismatch entirely (0012).

## Consequences

- A traded player can show under his old team on the roster page for up to a week, with a warning on `/admin`, while gold and predictions publish.
- A genuinely misfiled player whose latest team is new to him also gets the week before the build fails. One misfiled on a team he has long played for fails at once, since his run with that team is old.
- If Basketball-Reference's roster pages lag a trade by more than a week, the build fails as before.
