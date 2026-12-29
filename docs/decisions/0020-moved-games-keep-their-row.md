# 0020: A game Basketball-Reference moves keeps its row, and a leftover copy is deleted

**Status:** Accepted. **Decided:** 2026-12-29.

## Context

An unplayed game has no Basketball-Reference key, so a schedule row is matched on season, date and the two teams. When a game moved, its new date matched nothing and was stored as a second game, while the old date stayed `Scheduled` forever. IND at ATL and TOR at SAS moved from 2026-12-03 to 2026-12-02 and were each stored twice: the four teams had 83 games, and ATL and SAS were marked on a back-to-back on 2026-12-04.

## Decision

Each schedule scrape, before storing its rows, looks at unplayed games whose date is no longer listed (`_reconcile_moved_games` in `services/scraper/src/scrapers/games.py`):

- If the same home and away teams are listed on a date we have no game for, the stored game takes that date and keeps its id, predictions, odds and picks.
- If the listed game within a week is already stored, the old row is a leftover copy and is deleted with its predictions. Its odds and broadcast rows are unlinked, and a pick on it becomes void, as for any game that leaves the schedule.
- Otherwise nothing changes. A game that only disappears may be postponed with no date yet, or on a page that loaded short.

## Consequences

- Copies stored before this are removed by the first schedule scrape that runs it. No manual cleanup.
- A postponed game keeps its old date until Basketball-Reference lists a new one, then moves to it. Until then it still reads as pending ([operations.md](../operations.md)).
- A postponed game with no new date is deleted if the same teams meet at the same arena within a week. It comes back as a new game once it is listed again.
