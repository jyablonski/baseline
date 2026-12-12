# 0013: ESPN decides which game is the NBA Cup final, and scores it

**Status:** Accepted. **Decided:** 2026-12-12.

## Context

The Cup final is the one game that does not count in the standings, so it has to be told apart from every other Cup game. Basketball-Reference, the source for every other game, is unreliable for it. It marks the final "NBA Cup" like the group and knockout games. The final is not on the schedule until the semifinals are played. On 2026-12-12, the morning after Celtics 94, Spurs 84, it had no row, no box score page and "No games played on this date." Finding the final by its arena broke when it moved to Hinkle Fieldhouse, and finding it by its place among the Cup games still needs Basketball-Reference to list it.

ESPN's scoreboard, already read for national TV, gives the final a competition type of its own (`CC`). It did so for 2023, 2024, 2025 and 2026, and the semifinals are `STD`.

## Decision

- `scrapers/cup_final.py` stores the final from ESPN: teams, date, tip time, venue, and the score once the game is completed. It runs before the schedule scrape in the daily and the catch-up. It sends requests only in December, and none once the final is stored with its score.
- The final is the only game with an `espn` key in `source.game_external_ids`. A game with that key stays `Cup` whatever Basketball-Reference calls it, and a blank Basketball-Reference row cannot take its score away.
- Schedule rows are matched on season, date and the two teams in either order, not on season type or home side, so Basketball-Reference's row joins the stored game rather than duplicating it. Once it has a score, its home side wins, because its box score and play-by-play are read by that side.
- Box score and play-by-play still come only from Basketball-Reference. A final it has not listed is left out of both pending lists, since there is no page to fetch.
- The step is optional: if ESPN fails, the run goes on and Basketball-Reference's listing is classified by shape, as before.

## Consequences

- The final shows with its score the morning after, without player lines until Basketball-Reference publishes them.
- If Basketball-Reference never publishes it, the catch-up's end-of-window alert names the game that day, and nothing repeats the alert later.
- If Basketball-Reference lists the final with the sides swapped, the game flips but its stored pregame odds and predictions, kept by home side, do not. The scraper logs a warning. The two sources agreed in 2023, 2024 and 2025.
- The runs look back a week. `scrape-cup-final --date YYYY-MM-DD` fetches an older final of the current season, after a long outage or a rebuild.
- ESPN is not a fallback for any other game.
