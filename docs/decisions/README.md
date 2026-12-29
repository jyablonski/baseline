# Decisions

Short records of choices made on purpose, so nobody (person or agent) "fixes" them. One file per decision, numbered in the order they were recorded. Plans in `docs/plans/` are local scratch and gitignored; when a plan settles something durable, write it down here.

Each record has a status (`Accepted`, or `Superseded by NNNN`), the date it was decided where known, then Context, Decision and Consequences. Don't rewrite an accepted record to change it: add a new one that supersedes it.

| #                                                         | Decision                                                                                                                    |
| --------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| [0001](0001-single-season.md)                             | Only the current season is loaded and supported                                                                             |
| [0002](0002-champion-set-by-admin.md)                     | The live model is chosen in Admin, never by the ml job                                                                      |
| [0003](0003-no-pick-bankroll.md)                          | Picks have no starting bankroll or balance                                                                                  |
| [0004](0004-ingest-cadence-daily.md)                      | Odds and injuries are captured once a day                                                                                   |
| [0005](0005-no-follow-modules-on-hubs.md)                 | No followed-team module on the home page or `/teams`                                                                        |
| [0006](0006-ask-rules-backend-default.md)                 | Ask runs on the rules backend; the LLM path stays off                                                                       |
| [0007](0007-trends-against-earlier-games.md)              | Player trends compare the last 10 with the games before them                                                                |
| [0008](0008-trend-baseline-and-noise.md)                  | Trends compare with the previous 20 games this season, and count a change only past the usual swings                        |
| [0009](0009-active-means-on-a-roster.md)                  | A player is active, and on a team, only as a current roster says                                                            |
| [0010](0010-cookieless-self-hosted-analytics.md)          | Visitor analytics are cookieless and self-hosted (Umami)                                                                    |
| [0011](0011-injury-roster-mismatch-warns.md)              | An injury-report team that disagrees with the roster warns rather than failing dbt                                          |
| [0012](0012-roster-moves-are-dated.md)                    | A roster move is dated, and that date, not the transactions log, excuses a team mismatch in dbt (partly superseded by 0016) |
| [0013](0013-espn-decides-the-cup-final.md)                | ESPN decides which game is the NBA Cup final, and scores it                                                                 |
| [0014](0014-ratings-plot-marks.md)                        | The ratings plot marks a team's move from its earlier games, only past its usual swings                                     |
| [0015](0015-play-by-play-score-exceptions.md)             | A play-by-play that Basketball-Reference publishes short is listed in a seed, not patched                                   |
| [0016](0016-player-team-mismatch-grace.md)                | A player's team mismatch warns for a week before it fails dbt                                                               |
| [0017](0017-wow-reports-are-static-files.md)              | WoW raid reports are static files written by host cron and served by Caddy; no wow service (partly superseded by 0018)      |
| [0018](0018-wow-reports-on-raid-nights-and-from-admin.md) | WoW reports build by cron on raid nights only, and on demand from an `/admin` button                                        |
| [0019](0019-foul-team-from-box-score.md)                  | A play-by-play foul's team comes from the fouler's box score, not Basketball-Reference's column                             |
| [0020](0020-moved-games-keep-their-row.md)                | A game Basketball-Reference moves keeps its row; a leftover copy on the old date is deleted                                 |
