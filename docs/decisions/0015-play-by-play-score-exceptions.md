# 0015: A play-by-play that Basketball-Reference publishes short is listed, not patched

**Status:** Accepted. **Decided:** 2026-12-15.

## Context

`assert_play_by_play_final_score_matches` fails the build when a Final game's last scored play-by-play row does not carry its final score, which normally means a truncated or misparsed scrape. On 2026-12-15 it failed for UTA–MIN on 2026-12-14: the box score is 115–119 with Lauri Markkanen on 19 points, but Basketball-Reference's own play-by-play has none of his free throws and ends 114–119. Nothing was lost on our side: source and gold hold the same rows, the only gaps in `action_number` are quarter headers, and every made shot moves the score. A failing test stops the ml stage, so predictions went stale.

Inserting the missing free throw by hand was considered and rejected. Nobody knows when it happened, so placing it means inventing a period, a clock and a new score on every later row, which feeds win probability and scoring runs. A `--refresh` re-scrape would also overwrite it.

## Decision

- The seed `nba_play_by_play_score_exceptions` lists such games with the last play-by-play score Basketball-Reference publishes for them and the reason. The test skips a listed game only while its last score still equals the recorded one.
- A game goes on the list only after checking that the scrape matches Basketball-Reference's page and that the page itself is short.
- Stored play-by-play is never edited to agree with the box score.

## Consequences

- A listed game's play-by-play stays short by a few points, and anything summed from it (scoring runs, game flow) is short by the same amount.
- If Basketball-Reference corrects the page and the game is re-scraped (`scrape-play-by-play --game-id <id> --refresh`), the last score changes, the exception stops matching, and the test checks the game again. Delete its seed row then.
- Rows from earlier seasons do no harm when a season is dropped ([0001](0001-single-season.md)), but clear them out with the season.
