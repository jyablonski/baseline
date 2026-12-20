# 0019: A foul's team comes from the fouler's box score, not the column Basketball-Reference filed it in

**Status:** Accepted. **Decided:** 2026-12-19.

## Context

Basketball-Reference's play-by-play has no team field. The scraper takes a row's team from the column it sits in, and for fouls flips that to the other team for the types BRef usually files under the team that drew them (`_filed_under_fouled_team` in `services/scraper/src/scrapers/play_by_play.py`). The flip list grew one foul type at a time as `assert_play_by_play_foul_team_matches_fouler` caught them, most recently clear-path fouls (#73, 2026-12-15).

On 2026-12-19 the daily dbt build failed on SAS–CHI from 2026-12-18: `Clear path foul by J. Giddey` was credited to SAS. The flip credited the season's three earlier clear-path fouls correctly, so BRef had filed those under the fouled team; this one it filed under Giddey's own. The same foul type sits in either column from game to game, so no list of types can be right, and a re-scrape parses the same page the same way.

## Decision

- `fct_play_by_play` sets a foul's `team_id` to the fouler's team in that game's box score (`stg_player_game_logs`). The scraper's column guess is kept only as the fallback for a fouler with no box-score row.
- The override lives in the mart, which is rebuilt every run, not in the incremental `int_play_by_play_events`, so a box score that lands after the play-by-play still corrects the row.
- `assert_play_by_play_foul_team_matches_fouler` now checks the scraper's guess in `int_play_by_play_events`, not gold, and warns rather than fails: a row there means BRef filed a foul in an unexpected column, which gold already corrects. Don't add foul types to the scraper's flip lists to silence it.

## Consequences

- `source.play_by_play` and `silver.int_play_by_play_events` can still hold the column guess for a foul; only gold is corrected.
- A fouler missing from the box score keeps the guessed team, and nothing checks that row (the test inner-joins the box score). That happens rarely: one technical on a player with no box-score row this season up to 2026-12-19.
