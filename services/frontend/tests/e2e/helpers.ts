import { expect, type APIRequestContext, type Page } from "@playwright/test";

export const PRIMARY_NAV = ["Home", "Games", "Teams", "Players", "Social", "Ask"] as const;

export type MockApiOptions = {
  empty?: boolean;
  /** Answer every /api/v1 call with a 500 so ErrorState paths are reachable. */
  fail?: boolean;
  /** Delay every /api/v1 answer, so loading states actually paint. */
  delayMs?: number;
  /** Add a game two days after the default one, so /schedule has a day to page to. */
  scheduleSecondDay?: boolean;
  /**
   * Pad the blown-leads fixture to this many rows, all blown by MIA. The
   * single default row cannot reproduce layout shifts that depend on a full
   * table's height.
   */
  collapseRows?: number;
};

/** Detail the failing mock returns; ErrorState renders it verbatim. */
export const API_FAILURE_DETAIL = "Warehouse unavailable";

export async function mockApi(page: Page, options: MockApiOptions = {}) {
  await page.addInitScript((opts: MockApiOptions) => {
    const empty = Boolean(opts.empty);
    const fail = Boolean(opts.fail);
    const delayMs = Number(opts.delayMs ?? 0);
    const collapseRows = Number(opts.collapseRows ?? 1);
    const scheduleSecondDay = Boolean(opts.scheduleSecondDay);
    // Every intercepted URL, so specs can assert on the query params a control
    // actually sent rather than inferring it from unchanged mock rows.
    const calls: string[] = [];
    (window as unknown as { __API_CALLS__: string[] }).__API_CALLS__ = calls;
    const json = (body: unknown, status = 200) =>
      new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      });

    const originalFetch = window.fetch.bind(window);
    window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input instanceof Request ? input.url : input);
      if (!url.includes("/api/v1/")) {
        return originalFetch(input, init);
      }
      calls.push(url);
      if (delayMs > 0) {
        await new Promise((resolve) => setTimeout(resolve, delayMs));
      }
      if (fail) {
        return json({ detail: "Warehouse unavailable" }, 500);
      }

      if (url.includes("/query")) {
        return json({
          answer: "Kawhi Leonard has 12 back-to-back sets",
          data: [],
          sql: "cube:player_game_logs back-to-back",
          entities: [
            { kind: "player", label: "Kawhi Leonard" },
            { kind: "topic", label: "Back-to-backs" },
          ],
          follow_ups: ["Kawhi Leonard salary"],
        });
      }

      if (url.includes("/api/v1/transactions")) {
        return json({
          data: empty
            ? []
            : [
                {
                  transaction_key: "tx-1",
                  transaction_date: "2025-07-06",
                  season: "2025-26",
                  description:
                    "The Golden State Warriors signed Stephen Curry to a contract extension.",
                  team_count: 1,
                  player_count: 1,
                  source_url:
                    "https://www.basketball-reference.com/leagues/NBA_2026_transactions.html",
                  team_names: ["Golden State Warriors"],
                  team_abbreviations: ["GSW"],
                  player_names: ["Stephen Curry"],
                  linked_player_names: ["Stephen Curry"],
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 10, offset: 0 },
        });
      }

      if (url.includes("/status")) {
        return json({
          data: empty
            ? {
                last_scraped_at: null,
                player_count: 0,
                game_count: 0,
                season_count: 0,
                first_season: "2010-11",
                last_season: null,
              }
            : {
                last_scraped_at: "2026-09-04T04:12:00Z",
                player_count: 2314,
                game_count: 20486,
                season_count: 16,
                first_season: "2010-11",
                last_season: "2025-26",
              },
        });
      }

      // Social is matched ahead of /players and /teams: its paths are distinct,
      // but the generic branches below would swallow a future /social/players.
      if (url.includes("/social/")) {
        const page = (rows: unknown[]) =>
          json({ data: rows, meta: { total: rows.length, limit: 25, offset: 0 } });
        if (url.includes("/social/summary")) {
          return json({
            data: {
              post_count: empty ? 0 : 41,
              author_count: empty ? 0 : 33,
              reported_comment_count: empty ? 0 : 18204,
              captured_comment_count: empty ? 0 : 402,
              contested_post_count: empty ? 0 : 5,
              total_score: empty ? 0 : 120544,
              top_score: empty ? null : 12817,
              first_post_at: empty ? null : "2026-09-04T00:00:00Z",
              last_post_at: empty ? null : "2026-09-11T05:29:41Z",
              last_scraped_at: empty ? null : "2026-09-11T06:00:00Z",
            },
          });
        }
        if (url.includes("/comments")) {
          return page(
            empty
              ? []
              : [
                  {
                    reddit_id: "cmt1",
                    post_reddit_id: "zero1",
                    parent_id: "t3_zero1",
                    author: "DeadEyeDuncan21",
                    body: "Anyone whose case is built on a single conference finals run.",
                    score: 284,
                    created_utc: "2026-09-09T06:00:00Z",
                    permalink: "https://www.reddit.com/r/nba/comments/zero1/cmt1/",
                    is_top_level: true,
                    is_removed: false,
                    author_flair: ":bos-1: Celtics",
                    flair_scope: "team",
                    flair_team_abbreviation: "BOS",
                    flair_team_name: "Boston Celtics",
                  },
                ]
          );
        }
        if (url.includes("/social/posts")) {
          return page(
            empty
              ? []
              : [
                  {
                    reddit_id: "zero1",
                    subreddit: "nba",
                    title: "Most overrated players?",
                    author: "throwaway_hoopshead",
                    score: 0,
                    num_comments: 132,
                    created_utc: "2026-09-09T05:29:22Z",
                    permalink: "https://www.reddit.com/r/nba/comments/zero1/",
                    url: null,
                    flair: null,
                    is_self: true,
                    scraped_at: "2026-09-11T06:00:00Z",
                    tag: null,
                    source: "self",
                    content_type: "discussion",
                    is_contested: true,
                    discussion_ratio: 132,
                    captured_comment_count: 1,
                    top_comment_score: 284,
                    captured_comment_score: 284,
                    top_comment_leverage: null,
                    comment_concentration: null,
                    player_mentions: ["Jaylen Brown"],
                    team_mentions: ["Boston Celtics"],
                    author_flair: null,
                    flair_scope: null,
                    flair_team_abbreviation: null,
                    flair_team_name: null,
                  },
                ]
          );
        }
        if (url.includes("/social/entities")) {
          const isTeam = url.includes("entity_type=team");
          // limit=100 is the window before, read for Rising: the Clippers climb from 4.
          const before = url.includes("limit=100");
          return page(
            empty
              ? []
              : [
                  {
                    entity_id: isTeam ? "team-1" : "player-1",
                    entity_name: isTeam ? "LA Clippers" : "Kawhi Leonard",
                    entity_abbreviation: isTeam ? "LAC" : null,
                    entity_nickname: isTeam ? "Clippers" : null,
                    post_count: before && isTeam ? 4 : 9,
                    comment_count: 63,
                    total_post_score: 41022,
                    top_post_score: 12817,
                    primary_color: isTeam ? "#C8102E" : null,
                    alternate_color: null,
                  },
                ]
          );
        }
        if (url.includes("/social/fanbases")) {
          return page(
            empty
              ? []
              : [
                  {
                    flair_scope: "team",
                    flair_team_id: "team-1",
                    flair_team_abbreviation: "LAL",
                    flair_team_nickname: "Lakers",
                    label: "Los Angeles Lakers",
                    document_count: 84,
                    post_count: 9,
                    comment_count: 75,
                    author_count: 61,
                    primary_color: "#552583",
                    alternate_color: null,
                  },
                ]
          );
        }
        if (url.includes("/social/facets")) {
          return page(
            empty
              ? []
              : [
                  { key: "discussion", post_count: 15, contested_post_count: 5 },
                  { key: "highlight", post_count: 12, contested_post_count: 0 },
                ]
          );
        }
        const composition = url.includes("/social/composition");
        return page(
          empty
            ? []
            : [
                {
                  key: composition ? "self" : "Charania",
                  post_count: 14,
                  self_post_count: 9,
                  link_post_count: 5,
                  total_score: 24108,
                  top_score: 5000,
                  avg_score: 1842,
                  median_score: 1842,
                  total_comments: 4000,
                  median_comments: 318,
                  median_discussion_ratio: 0.2,
                },
              ]
        );
      }

      if (url.includes("/season-stats")) {
        return json({
          data: empty
            ? []
            : [
                {
                  player_id: "00000000-0000-4000-8000-000000202695",
                  season: "2025-26",
                  games_played: 74,
                  ppg: 23.4,
                  rpg: 6.1,
                  apg: 3.2,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 50, offset: 0 },
        });
      }

      if (url.includes("/game-log")) {
        return json({
          data: empty
            ? []
            : [
                {
                  game_date: "2025-10-22",
                  opponent_abbreviation: "GSW",
                  location: "home",
                  result: "W",
                  minutes: 36.5,
                  points: 28,
                  rebounds: 8,
                  assists: 6,
                  is_back_to_back: false,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 500, offset: 0 },
        });
      }

      // Before "/players" and the "/teams/{id}" regex, which would swallow them.
      if (url.includes("/trend")) {
        const trend = (player_id: string, full_name: string) => ({
          player_id,
          full_name,
          team_id: "1610612744",
          season: "2025-26",
          games_played: 18,
          window_games: 10,
          baseline_games: 8,
          window_start_date: "2025-11-24",
          window_end_date: "2026-01-06",
          trend_direction: "up",
          trend_rank: 4,
          stats: [
            {
              stat: "mvp_game_score",
              last_10: 27.4,
              baseline: 21.9,
              season: 25.0,
              change: 5.5,
              z: 2.6,
              changed: true,
              games: [26.4, 27.4, 28.4, 26.4, 27.4, 28.4, 26.4, 27.4, 28.4, 26.4],
            },
            {
              stat: "game_score",
              last_10: 23.1,
              baseline: 19.0,
              season: 21.3,
              change: 4.1,
              z: 2.1,
              changed: true,
              games: [22.1, 23.1, 24.1, 22.1, 23.1, 24.1, 22.1, 23.1, 24.1, 22.1],
            },
            {
              stat: "points",
              last_10: 29.8,
              baseline: 24.1,
              season: 27.3,
              change: 5.7,
              z: 2.4,
              changed: true,
              games: [28.8, 29.8, 30.8, 28.8, 29.8, 30.8, 28.8, 29.8, 30.8, 28.8],
            },
            {
              stat: "rebounds",
              last_10: 6.8,
              baseline: 7.0,
              season: 6.9,
              change: -0.2,
              z: 0.4,
              changed: false,
              games: [5.8, 6.8, 7.8, 5.8, 6.8, 7.8, 5.8, 6.8, 7.8, 5.8],
            },
            {
              stat: "assists",
              last_10: 4.1,
              baseline: 3.9,
              season: 4.0,
              change: 0.2,
              z: 0.4,
              changed: false,
              games: [3.1, 4.1, 5.1, 3.1, 4.1, 5.1, 3.1, 4.1, 5.1, 3.1],
            },
            {
              stat: "steals",
              last_10: 1.6,
              baseline: 1.5,
              season: 1.6,
              change: 0.1,
              z: 0.4,
              changed: false,
              games: [0.6, 1.6, 2.6, 0.6, 1.6, 2.6, 0.6, 1.6, 2.6, 0.6],
            },
            {
              stat: "blocks",
              last_10: 0.5,
              baseline: 0.6,
              season: 0.5,
              change: -0.1,
              z: 0.4,
              changed: false,
              games: [-0.5, 0.5, 1.5, -0.5, 0.5, 1.5, -0.5, 0.5, 1.5, -0.5],
            },
            {
              stat: "three_pointers_made",
              last_10: 2.4,
              baseline: 2.1,
              season: 2.3,
              change: 0.3,
              z: 0.4,
              changed: false,
              games: [1.4, 2.4, 3.4, 1.4, 2.4, 3.4, 1.4, 2.4, 3.4, 1.4],
            },
            {
              stat: "turnovers",
              last_10: 1.9,
              baseline: 2.0,
              season: 1.9,
              change: -0.1,
              z: 0.4,
              changed: false,
              games: [0.9, 1.9, 2.9, 0.9, 1.9, 2.9, 0.9, 1.9, 2.9, 0.9],
            },
            {
              stat: "true_shooting_pct",
              last_10: 0.634,
              baseline: 0.581,
              season: 0.611,
              change: 0.053,
              z: 2.0,
              changed: true,
              games: [0.614, 0.634, 0.654, 0.614, 0.634, 0.654, 0.614, 0.634, 0.654, 0.614],
            },
            {
              stat: "plus_minus",
              last_10: 4.2,
              baseline: 1.0,
              season: 2.8,
              change: 3.2,
              z: 0.4,
              changed: false,
              games: [3.2, 4.2, 5.2, 3.2, 4.2, 5.2, 3.2, 4.2, 5.2, 3.2],
            },
            {
              stat: "minutes",
              last_10: 34.0,
              baseline: 33.1,
              season: 33.6,
              change: 0.9,
              z: 0.4,
              changed: false,
              games: [33.0, 34.0, 35.0, 33.0, 34.0, 35.0, 33.0, 34.0, 35.0, 33.0],
            },
          ],
        });
        if (url.includes("/teams/")) {
          const rows = empty
            ? []
            : [trend("00000000-0000-4000-8000-000000000101", "Stephen Curry")];
          return json({ data: rows, meta: { total: rows.length, limit: rows.length, offset: 0 } });
        }
        return json({
          data: empty ? null : trend("00000000-0000-4000-8000-000000202695", "Kawhi Leonard"),
        });
      }

      if (url.includes("/back-to-backs")) {
        return json({
          data: {
            player_id: "00000000-0000-4000-8000-000000202695",
            player_name: "Kawhi Leonard",
            total_back_to_backs: 12,
            games_played_in_b2b: 10,
            avg_pts_b2b: 24.1,
            avg_pts_non_b2b: 26.4,
          },
        });
      }

      if (url.includes("/players/value")) {
        const value = (
          index: number,
          full_name: string,
          team: string,
          mvp_score: number,
          salary: number
        ) => ({
          player_id: `00000000-0000-4000-8000-0000000009${String(index).padStart(2, "0")}`,
          full_name,
          team_id: team,
          team_abbreviation: team,
          mvp_season: "2025-26",
          mvp_score,
          mvp_rank: index,
          games_played: 70,
          salary,
          salary_season: "2026-27",
        });
        const rows = [
          value(1, "Nikola Jokic", "DEN", 38.1, 55_000_000),
          value(2, "Stephen Curry", "GSW", 30.2, 59_000_000),
          value(11, "Bargain Guard", "GSW", 24.0, 2_500_000),
          value(12, "Solid Wing", "LAL", 18.0, 20_000_000),
          value(13, "Role Player", "LAL", 12.0, 12_000_000),
          value(14, "Max Mistake", "DEN", 6.0, 48_000_000),
        ];
        return json({
          data: empty ? [] : rows,
          meta: { total: empty ? 0 : rows.length, limit: rows.length, offset: 0 },
        });
      }

      if (url.includes("/players/compare/head-to-head")) {
        return json({
          data: {
            games_played: 0,
            players: [],
            games: [],
          },
        });
      }

      if (url.includes("/players/compare")) {
        return json({
          data: empty
            ? []
            : [
                {
                  player_id: "00000000-0000-4000-8000-000000202695",
                  full_name: "Kawhi Leonard",
                  team_abbreviation: "LAC",
                  position: "F",
                  career_games_played: 700,
                  seasons_played: 12,
                  first_season: "2011-12",
                  last_season: "2024-25",
                  career_ppg: 19.2,
                  career_rpg: 6.4,
                  career_apg: 3.0,
                },
                {
                  player_id: "00000000-0000-4000-8000-000000201939",
                  full_name: "Stephen Curry",
                  team_abbreviation: "GSW",
                  position: "G",
                  career_games_played: 1000,
                  seasons_played: 16,
                  first_season: "2009-10",
                  last_season: "2024-25",
                  career_ppg: 24.6,
                  career_rpg: 4.7,
                  career_apg: 6.4,
                },
              ],
          meta: { total: empty ? 0 : 2, limit: 2, offset: 0 },
        });
      }

      // Player ids are UUIDs since the provider-independent identity migration.
      const playerMatch = url.match(/\/players\/([0-9a-f-]{36})/i);
      if (playerMatch) {
        const playerId = playerMatch[1];
        const curry = playerId === "00000000-0000-4000-8000-000000201939";
        return json({
          data: {
            player_id: playerId,
            full_name: curry ? "Stephen Curry" : "Kawhi Leonard",
            position: curry ? "G" : "F",
            team_abbreviation: curry ? "GSW" : "LAC",
            is_active: true,
            first_name: curry ? "Stephen" : "Kawhi",
            last_name: curry ? "Curry" : "Leonard",
            career_games_played: curry ? 1000 : 700,
            seasons_played: curry ? 16 : 12,
            first_season: curry ? "2009-10" : "2011-12",
            last_season: "2024-25",
            career_ppg: curry ? 24.6 : 19.2,
            career_rpg: curry ? 4.7 : 6.4,
            career_apg: curry ? 6.4 : 3.0,
            current_season_salary: curry ? 55761217 : 45000000,
            current_remaining_guaranteed: curry ? 101000000 : 90000000,
            current_contract_season: "2024-25",
          },
        });
      }

      if (url.includes("/players")) {
        return json({
          data: empty
            ? []
            : [
                {
                  player_id: "00000000-0000-4000-8000-000000202695",
                  full_name: "Kawhi Leonard",
                  position: "F",
                  team_abbreviation: "LAC",
                  is_active: true,
                  career_games_played: 700,
                  career_ppg: 19.2,
                  mvp_season: "2025-26",
                  mvp_score: 21.4,
                  mvp_rank: 12,
                  last_10_games: 10,
                  last_10_end_date: "2026-02-08",
                  last_10_mvp_game_score: 27.3,
                  last_10_ppg: 28.9,
                  last_10_rpg: 6.4,
                  last_10_apg: 4.1,
                  last_10_rank: 2,
                  trend_direction: "up",
                },
                {
                  player_id: "00000000-0000-4000-8000-000000201939",
                  full_name: "Stephen Curry",
                  position: "G",
                  team_abbreviation: "GSW",
                  is_active: true,
                  career_games_played: 1000,
                  career_ppg: 24.6,
                  mvp_season: "2025-26",
                  mvp_score: 24.9,
                  mvp_rank: 5,
                },
              ],
          meta: { total: empty ? 0 : 2, limit: 25, offset: 0 },
        });
      }

      // Before the /games and /teams branches, which would claim these URLs.
      if (url.includes("/injuries")) {
        const curry = {
          player_id: "00000000-0000-4000-8000-000000000101",
          player_name: "Stephen Curry",
          team_id: 1610612744,
          injury_status: "Out",
          injury_detail: "Ankle",
          description: "Out (Ankle) - Left ankle sprain.",
          update_date: "2026-10-19",
          is_notable: true,
        };
        const rows = empty
          ? []
          : url.includes("/games/0022500999/injuries")
            ? [
                {
                  ...curry,
                  game_id: "0022500999",
                  side: "home",
                  snapshot_date: "2026-10-20",
                  played: null,
                },
              ]
            : url.includes("/games/")
              ? []
              : [{ ...curry, team_abbreviation: "GSW" }];
        return json({ data: rows, meta: { total: rows.length, limit: rows.length, offset: 0 } });
      }

      if (url.includes("/season-games")) {
        const games = empty
          ? []
          : [
              {
                game_id: "0022400001",
                season: "2025-26",
                game_date: "2026-04-10",
                status: "Final",
                is_home: false,
                opponent_team_id: 1610612741,
                opponent_abbreviation: "CHI",
                team_score: 112,
                opponent_score: 104,
                result: "W",
                is_back_to_back: false,
              },
              {
                game_id: "0022500999",
                season: "2025-26",
                game_date: "2026-04-11",
                start_time_et: "22:00",
                status: "Scheduled",
                is_home: true,
                opponent_team_id: 1610612747,
                opponent_abbreviation: "LAL",
                win_probability: 0.62,
                is_back_to_back: true,
              },
            ];
        return json({ data: games, meta: { total: games.length, limit: games.length, offset: 0 } });
      }

      if (url.includes("/teams/") && url.includes("/stats")) {
        const metrics = {
          offensive_rating: 118.4,
          defensive_rating: 108.6,
          net_rating: 9.8,
          pace: 97.2,
          points_per_game: 115.1,
          opponent_points_per_game: 105.6,
          effective_fg_pct: 0.551,
          opponent_effective_fg_pct: 0.52,
          three_pointers_made_per_game: 12.4,
          three_point_pct: 0.362,
          three_point_attempt_rate: 0.39,
          free_throw_rate: 0.284,
          offensive_rebound_pct: 0.348,
          defensive_rebound_pct: 0.72,
          turnover_pct: 0.139,
          opponent_turnover_pct: 0.162,
          assist_rate: 0.583,
        };
        const ranks = Object.fromEntries(
          Object.keys(metrics).map((key, index) => [`${key}_rank`, index + 1])
        );
        const split = (name: string, games: number) => ({
          season: "2025-26",
          split: name,
          games,
          wins: Math.ceil(games * 0.6),
          losses: games - Math.ceil(games * 0.6),
          games_with_possessions: games,
          team_count: 30,
          ...metrics,
          ...ranks,
        });
        const rows = empty ? [] : [split("season", 82), split("last_10", 10)];
        return json({ data: rows, meta: { total: rows.length, limit: rows.length, offset: 0 } });
      }

      if (url.includes("/teams/") && url.includes("/roster")) {
        const rows = empty
          ? []
          : [
              {
                player_id: "00000000-0000-4000-8000-000000000101",
                full_name: "Stephen Curry",
                position: "G",
                jersey_number: "30",
                season: "2025-26",
                games_played: 70,
                minutes: 32.4,
                points: 26.4,
                rebounds: 4.5,
                assists: 6.1,
                steals: 1.1,
                blocks: 0.4,
                turnovers: 2.9,
                three_pointers_made: 4.6,
                true_shooting_pct: 0.62,
                plus_minus: 5.2,
                game_score: 21.8,
                mvp_score: 20.4,
                mvp_rank: 9,
              },
            ];
        return json({ data: rows, meta: { total: rows.length, limit: rows.length, offset: 0 } });
      }

      if (url.includes("/teams/") && url.includes("/games")) {
        return json({
          data: empty
            ? []
            : [
                {
                  game_id: "0022400001",
                  season: "2025-26",
                  game_date: "2024-10-22",
                  location: "away",
                  opponent_abbreviation: "CHI",
                  team_score: 118,
                  opponent_score: 110,
                  is_win: true,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 82, offset: 0 },
        });
      }

      if (url.includes("/teams/") && url.includes("/record")) {
        return json({
          data: {
            team_id: 1610612744,
            team_name: "Golden State Warriors",
            wins: 10,
            losses: 5,
            win_pct: 0.667,
            games: 15,
          },
        });
      }

      if (/\/teams\/\d+/.test(url)) {
        return json({
          data: {
            team_id: 1610612744,
            abbreviation: "GSW",
            team_name: "Golden State Warriors",
            conference: "West",
            division: "Pacific",
            city: "San Francisco",
            nickname: "Warriors",
            arena_name: "Chase Center",
            arena_latitude: 37.76806,
            arena_longitude: -122.3875,
            current_season_payroll: 51000000,
            current_remaining_guaranteed: 120000000,
            current_contract_season: "2024-25",
            record_season: "2025-26",
            season_record: { wins: 50, losses: 32, win_pct: 0.61, games: 82 },
            play_in_record: { wins: 1, losses: 0, win_pct: 1, games: 1 },
            playoff_record: { wins: 4, losses: 4, win_pct: 0.5, games: 8 },
            luxury_tax: 170814000,
            first_apron: 178132000,
            second_apron: 188931000,
            over_luxury_tax: false,
            over_first_apron: false,
            over_second_apron: false,
            standing: {
              season: "2025-26",
              conference: "West",
              conference_rank: 1,
              wins: 50,
              losses: 32,
              games_back: 0,
            },
          },
        });
      }

      if (url.includes("/teams")) {
        return json({
          data: empty
            ? []
            : [
                {
                  team_id: 1610612744,
                  abbreviation: "GSW",
                  team_name: "Golden State Warriors",
                  conference: "West",
                  division: "Pacific",
                  city: "San Francisco",
                  nickname: "Warriors",
                  wins: 50,
                  losses: 32,
                  win_pct: 0.61,
                  offensive_rating: 114.8,
                  defensive_rating: 112.1,
                  net_rating: 2.7,
                  last_10_wins: 8,
                  last_10_losses: 2,
                  last_10_offensive_rating: 119.6,
                  last_10_defensive_rating: 108.3,
                  last_10_net_rating: 11.3,
                  earlier_games: 14,
                  earlier_offensive_rating: 111.4,
                  earlier_defensive_rating: 114.8,
                  earlier_net_rating: -3.4,
                  ratings_changed: true,
                },
                {
                  team_id: 1610612738,
                  abbreviation: "BOS",
                  team_name: "Boston Celtics",
                  conference: "East",
                  division: "Atlantic",
                  city: "Boston",
                  nickname: "Celtics",
                  wins: 61,
                  losses: 21,
                  win_pct: 0.744,
                  offensive_rating: 116.4,
                  defensive_rating: 109.2,
                  net_rating: 7.2,
                  last_10_wins: 4,
                  last_10_losses: 6,
                  last_10_offensive_rating: 109.4,
                  last_10_defensive_rating: 113.0,
                  last_10_net_rating: -3.6,
                  earlier_games: 14,
                  earlier_offensive_rating: 121.3,
                  earlier_defensive_rating: 106.5,
                  earlier_net_rating: 14.8,
                  ratings_changed: true,
                },
                {
                  team_id: 1610612748,
                  abbreviation: "MIA",
                  team_name: "Miami Heat",
                  conference: "East",
                  division: "Southeast",
                  city: "Miami",
                  nickname: "Heat",
                  wins: 44,
                  losses: 38,
                  win_pct: 0.537,
                  offensive_rating: 111.2,
                  defensive_rating: 110.9,
                  net_rating: 0.3,
                  last_10_wins: 5,
                  last_10_losses: 5,
                  last_10_offensive_rating: 112.0,
                  last_10_defensive_rating: 111.5,
                  last_10_net_rating: 0.5,
                  earlier_games: 14,
                  earlier_offensive_rating: 110.6,
                  earlier_defensive_rating: 110.5,
                  earlier_net_rating: 0.1,
                  ratings_changed: false,
                },
              ],
          meta: { total: empty ? 0 : 3, limit: 50, offset: 0 },
        });
      }

      if (url.includes("/standings")) {
        return json({
          data: empty
            ? []
            : [
                {
                  team_id: 1610612744,
                  abbreviation: "GSW",
                  team_name: "Golden State Warriors",
                  season: "2025-26",
                  season_type: "Regular Season",
                  as_of_date: "2025-04-13",
                  conference: "West",
                  division: "Pacific",
                  conference_rank: 1,
                  division_rank: 1,
                  wins: 50,
                  losses: 32,
                  win_pct: 0.61,
                  games_back: 0,
                  streak: "W5",
                  last_10: "8-2",
                  net_rating: 9.8,
                },
                {
                  team_id: 1610612741,
                  abbreviation: "CHI",
                  team_name: "Chicago Bulls",
                  season: "2025-26",
                  season_type: "Regular Season",
                  as_of_date: "2025-04-13",
                  conference: "East",
                  division: "Central",
                  conference_rank: 5,
                  division_rank: 2,
                  wins: 45,
                  losses: 37,
                  win_pct: 0.549,
                  games_back: 4,
                  streak: "W2",
                  last_10: "5-5",
                },
              ],
          meta: { total: empty ? 0 : 2, limit: 50, offset: 0 },
        });
      }

      if (url.includes("/seasons")) {
        return json({
          data: empty ? [] : [{ season: "2025-26" }, { season: "2024-25" }],
          meta: { total: empty ? 0 : 2, limit: 2, offset: 0 },
        });
      }

      // Before /schedule, which would swallow it: the days the schedule's picker marks.
      if (url.includes("/schedule/dates")) {
        const fromDate = new URL(url, "http://localhost").searchParams.get("from_date");
        const dates = empty
          ? []
          : [
              { game_date: "2026-10-22", season: "2025-26", game_count: 1 },
              ...(scheduleSecondDay
                ? [{ game_date: "2026-10-24", season: "2025-26", game_count: 1 }]
                : []),
            ].filter((day) => !fromDate || day.game_date >= fromDate);
        return json({ data: dates, meta: { total: dates.length, limit: dates.length, offset: 0 } });
      }

      if (url.includes("/schedule")) {
        const fromDate = new URL(url, "http://localhost").searchParams.get("from_date");
        const games = empty
          ? []
          : [
              {
                game_id: "0022500999",
                season: "2025-26",
                game_date: "2026-10-22",
                status: "Scheduled",
                home_team_id: 1610612744,
                away_team_id: 1610612747,
                home_team_abbreviation: "GSW",
                away_team_abbreviation: "LAL",
                arena: "Chase Center",
                arena_city: "San Francisco",
                national_tv: "ESPN",
                prediction_model_version: "elo-v0",
                home_win_probability: 0.62,
                away_win_probability: 0.38,
                home_moneyline: -150,
                away_moneyline: 130,
                home_spread: -3.5,
                injuries_out: 1,
                injuries_listed: 0,
                has_key_injury: true,
                key_players_out: 1,
                // LAL lost at SAC the night before: the B2B badge's popover.
                away_is_back_to_back: true,
                away_last_night_opponent_abbreviation: "SAC",
                away_last_night_was_home: false,
                away_last_night_score: 108,
                away_last_night_opponent_score: 115,
              },
              ...(scheduleSecondDay
                ? [
                    {
                      game_id: "0022501000",
                      season: "2025-26",
                      game_date: "2026-10-24",
                      status: "Scheduled",
                      home_team_id: 1610612748,
                      away_team_id: 1610612749,
                      home_team_abbreviation: "MIA",
                      away_team_abbreviation: "MIL",
                      arena: "Kaseya Center",
                      arena_city: "Miami",
                    },
                  ]
                : []),
            ].filter((game) => !fromDate || game.game_date >= fromDate);
        return json({
          data: games,
          meta: { total: games.length, limit: 50, offset: 0 },
        });
      }

      if (url.includes("/predictions/weights")) {
        return json({
          data: empty
            ? null
            : {
                model_version: "elo-v0",
                as_of: "2026-01-15T08:00:00",
                settings: { home_court_points: 4.6 },
              },
        });
      }

      if (url.includes("/predictions/calibration")) {
        return json({
          data: empty ? [] : [{ bucket: "60–70%", predicted: 0.65, actual: 0.7, n: 16 }],
        });
      }

      if (url.includes("/predictions/games")) {
        const calls = empty
          ? []
          : [
              {
                game_id: "0022400001",
                game_date: "2026-01-15",
                home_team_abbreviation: "GSW",
                away_team_abbreviation: "LAL",
                model_wp: 0.62,
                home_won: true,
              },
            ];
        return json({ data: calls, meta: { total: calls.length, limit: 20, offset: 0 } });
      }

      if (url.includes("/predictions/scorecard")) {
        return json({
          data: {
            champion_model_version: empty ? null : "elo-v0",
            rows: empty
              ? []
              : [
                  {
                    season: "2025-26",
                    model_name: "elo",
                    model_version: "elo-v0",
                    is_champion: true,
                    n: 1230,
                    logloss: 0.651,
                    brier: 0.228,
                    accuracy: 0.641,
                    home_always_accuracy: 0.552,
                    calibration_error: 0.031,
                    market_n: 900,
                    market_logloss: 0.62,
                    market_brier: 0.213,
                  },
                ],
          },
        });
      }

      if (url.includes("/games/0022400002/play-by-play")) {
        const events = [
          { period: 1, elapsed_seconds: 120, score_home: 2, score_away: 12 },
          { period: 2, elapsed_seconds: 900, score_home: 40, score_away: 61 },
          { period: 3, elapsed_seconds: 1900, score_home: 78, score_away: 90 },
          { period: 4, elapsed_seconds: 2700, score_home: 112, score_away: 113 },
          { period: 4, elapsed_seconds: 2870, score_home: 118, score_away: 115 },
        ].map((event, index) => ({
          game_id: "0022400002",
          action_number: index + 1,
          clock: null,
          ...event,
          score_differential: event.score_home - event.score_away,
        }));
        return json({ data: events, meta: { total: events.length, limit: 0, offset: 0 } });
      }

      if (url.includes("/play-by-play")) {
        return json({ data: [], meta: { total: 0, limit: 0, offset: 0 } });
      }

      // The comeback game the collapse table links to.
      if (url.includes("/box-score")) {
        return json({
          data: empty
            ? []
            : [
                {
                  player_id: "00000000-0000-4000-8000-000000202695",
                  player_name: "Kawhi Leonard",
                  team_id: "00000000-0000-4000-8000-000001610612746",
                  team_abbreviation: "LAC",
                  team_name: "LA Clippers",
                  location: "home",
                  minutes: 36,
                  points: 28,
                  rebounds: 8,
                  assists: 5,
                  field_goals_made: 10,
                  field_goals_attempted: 21,
                  field_goal_pct: 0.476,
                  three_pointers_made: 2,
                  three_pointers_attempted: 6,
                  three_point_pct: 0.333,
                  free_throws_made: 6,
                  free_throws_attempted: 8,
                  free_throw_pct: 0.75,
                  true_shooting_pct: 0.571,
                  plus_minus: -7,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 1, offset: 0 },
        });
      }

      if (url.includes("/games/0022400002/flow")) {
        return json({
          data: {
            game_id: "0022400002",
            season: "2025-26",
            game_date: "2024-11-02",
            home_team_abbreviation: "BOS",
            away_team_abbreviation: "MIA",
            home_score: 118,
            away_score: 115,
            has_play_by_play: true,
            scoring_play_count: 97,
            max_lead: 21,
            max_home_lead: 3,
            max_away_lead: 21,
            winning_team_abbreviation: "BOS",
            lead_changes: 4,
            ties: 3,
            home_lead_pct: 0.18,
            away_lead_pct: 0.74,
            tied_pct: 0.08,
            largest_lead_blown: 21,
            blown_lead_team_abbreviation: "MIA",
            comeback_team_abbreviation: "BOS",
            blown_lead_period: 3,
            winner_margin_entering_fourth: -9,
            is_wire_to_wire: false,
            overtime_periods: 0,
          },
        });
      }

      if (url.includes("/flow")) {
        return json({
          data: {
            game_id: "0022400001",
            season: "2025-26",
            game_date: "2024-10-22",
            home_team_id: 1610612744,
            away_team_id: 1610612747,
            home_team_abbreviation: "GSW",
            away_team_abbreviation: "LAL",
            has_play_by_play: false,
          },
        });
      }

      if (url.includes("/games/collapses")) {
        const search = new URL(url, window.location.origin).searchParams;
        const team = search.get("team");
        const rows = empty
          ? []
          : [
              {
                game_id: "0022400002",
                season: "2025-26",
                game_date: "2024-11-02",
                home_team_abbreviation: "BOS",
                away_team_abbreviation: "MIA",
                home_score: 118,
                away_score: 115,
                largest_lead_blown: 21,
                blown_lead_team_abbreviation: "MIA",
                comeback_team_abbreviation: "BOS",
                blown_lead_period: 3,
                winner_margin_entering_fourth: -9,
                lead_changes: 4,
                overtime_periods: 0,
              },
            ];
        const padded =
          rows.length === 0
            ? rows
            : Array.from({ length: collapseRows }, (_, index) => ({
                ...rows[0],
                game_id: index === 0 ? rows[0].game_id : `002240100${index}`,
                largest_lead_blown: rows[0].largest_lead_blown - index,
              }));
        const filtered = padded.filter(
          (row) =>
            !team ||
            row.blown_lead_team_abbreviation === team ||
            row.comeback_team_abbreviation === team
        );
        return json({
          data: filtered,
          meta: { total: filtered.length, limit: 10, offset: 0 },
        });
      }

      if (url.includes("/games/closest")) {
        return json({
          data: empty
            ? []
            : [
                {
                  game_id: "0022400002",
                  season: "2025-26",
                  game_date: "2024-11-02",
                  home_team_abbreviation: "BOS",
                  home_score: 118,
                  away_team_abbreviation: "MIA",
                  away_score: 115,
                  winning_team_abbreviation: "BOS",
                  final_margin: 3,
                  lead_changes: 4,
                  overtime_periods: 0,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 10, offset: 0 },
        });
      }

      if (url.includes("/games/largest-margins")) {
        return json({
          data: empty
            ? []
            : [
                {
                  game_id: "0022400001",
                  season: "2025-26",
                  game_date: "2024-10-22",
                  home_team_abbreviation: "GSW",
                  home_score: 120,
                  away_team_abbreviation: "LAL",
                  away_score: 110,
                  winning_team_abbreviation: "GSW",
                  final_margin: 10,
                  is_wire_to_wire: true,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 10, offset: 0 },
        });
      }

      // Two game days: the newest is the default, the older one is a step back.
      if (url.includes("/games/dates")) {
        const dates = empty
          ? []
          : [
              { game_date: "2024-10-22", season: "2025-26", game_count: 1 },
              { game_date: "2024-10-20", season: "2025-26", game_count: 1 },
            ];
        return json({ data: dates, meta: { total: dates.length, limit: dates.length, offset: 0 } });
      }

      if (url.includes("/games/upsets")) {
        return json({
          data: empty
            ? []
            : [
                {
                  game_id: "0022400001",
                  season: "2025-26",
                  season_type: "Regular Season",
                  game_date: "2024-10-22",
                  home_team_id: 1610612744,
                  home_team_abbreviation: "GSW",
                  away_team_id: 1610612747,
                  away_team_abbreviation: "LAL",
                  home_score: 120,
                  away_score: 110,
                  winning_team_id: 1610612744,
                  winner_location: "home",
                  winner_market_wp: 0.31,
                  model_winner_wp: 0.47,
                  upset_magnitude: 1.17,
                  upset_rank: 1,
                  model_called_upset: false,
                },
              ],
          meta: { total: empty ? 0 : 1, limit: 25, offset: 0 },
        });
      }

      // The week strip's counts, from the same fixtures as /games and /schedule.
      if (url.includes("/games/days")) {
        const params = new URL(url, "http://localhost").searchParams;
        const from = params.get("from") ?? "";
        const to = params.get("to") ?? "";
        const days = empty
          ? []
          : [
              { date: "2024-10-20", total: 1, final: 1, live: 0, scheduled: 0 },
              { date: "2024-10-22", total: 1, final: 1, live: 0, scheduled: 0 },
              { date: "2026-10-22", total: 1, final: 0, live: 0, scheduled: 1 },
              ...(scheduleSecondDay
                ? [{ date: "2026-10-24", total: 1, final: 0, live: 0, scheduled: 1 }]
                : []),
            ].filter((day) => day.date >= from && day.date <= to);
        return json({ data: days, meta: { total: days.length, limit: days.length, offset: 0 } });
      }

      // One game by id. After /games/highlights, /games/collapses,
      // /games/closest, /games/largest-margins, /games/dates, /games/days and /games/upsets,
      // which would otherwise read as an id.
      const singleGame = url.match(/\/api\/v1\/games\/([^/?]+)(?:\?|$)/);
      if (singleGame) {
        const base = {
          season: "2025-26",
          season_type: "Regular Season",
          home_wins: 0,
          home_losses: 0,
          away_wins: 0,
          away_losses: 0,
          home_streak: null,
          home_last_10: null,
          away_streak: null,
          away_last_10: null,
          lead_highlight: null,
          lead_highlight_detail: null,
        };
        const games: Record<string, Record<string, unknown>> = {
          "0022400001": {
            ...base,
            game_id: "0022400001",
            game_date: "2024-10-22",
            status: "Final",
            home_team_id: 1610612744,
            away_team_id: 1610612747,
            home_team_abbreviation: "GSW",
            away_team_abbreviation: "LAL",
            home_score: 120,
            away_score: 110,
          },
          "0022400002": {
            ...base,
            game_id: "0022400002",
            game_date: "2024-11-02",
            status: "Final",
            home_team_id: 1610612738,
            away_team_id: 1610612748,
            home_team_abbreviation: "BOS",
            away_team_abbreviation: "MIA",
            home_team_name: "Boston Celtics",
            away_team_name: "Miami Heat",
            home_score: 118,
            away_score: 115,
            home_win_probability: 0.55,
            away_win_probability: 0.45,
            lead_highlight: "BOS erase a 21-point deficit",
          },
          "0022500999": {
            ...base,
            game_id: "0022500999",
            game_date: "2026-10-22",
            start_time_et: "22:00",
            status: "Scheduled",
            home_team_id: 1610612744,
            away_team_id: 1610612747,
            home_team_abbreviation: "GSW",
            away_team_abbreviation: "LAL",
            home_team_name: "Golden State Warriors",
            away_team_name: "Los Angeles Lakers",
            arena: "Chase Center",
            national_tv: "ESPN",
            home_score: null,
            away_score: null,
            home_wins: 3,
            home_losses: 1,
            away_wins: 2,
            away_losses: 2,
            home_streak: "W2",
            home_last_10: "3-1",
            away_streak: "L1",
            away_last_10: "2-2",
            home_win_probability: 0.62,
            away_win_probability: 0.38,
            home_moneyline: -150,
            away_moneyline: 130,
            home_spread: -3.5,
            prediction_breakdown: {
              points_per_logit: 8,
              parts: [
                { key: "strength", points: 2.6 },
                { key: "home_court", points: 1.3 },
              ],
              settings: { home_court_points: 1.3, home_games: 154, home_win_rate: 0.52 },
            },
          },
        };
        const game = games[singleGame[1]];
        return game ? json({ data: game }) : json({ detail: "Game not found" }, 404);
      }

      if (url.includes("/games") && url.includes("game_date=2024-10-20")) {
        return json({
          data: [
            {
              game_id: "0022400002",
              season: "2025-26",
              season_type: "Regular Season",
              game_date: "2024-10-20",
              home_team_id: 1610612738,
              away_team_id: 1610612748,
              home_team_abbreviation: "BOS",
              away_team_abbreviation: "MIA",
              home_score: 118,
              away_score: 115,
              score_margin: 3,
              lead_highlight: "Celtics erase a 21-point deficit",
            },
          ],
          meta: { total: 1, limit: 20, offset: 0 },
        });
      }

      if (url.includes("/games")) {
        // A day other than the fixture's has no finals; no date is the latest slate.
        const gameDate = new URL(url, "http://localhost").searchParams.get("game_date");
        const otherDay = gameDate != null && gameDate !== "2024-10-22";
        return json({
          data:
            empty || otherDay
              ? []
              : [
                  {
                    game_id: "0022400001",
                    season: "2025-26",
                    season_type: "Regular Season",
                    game_date: "2024-10-22",
                    home_team_id: 1610612744,
                    away_team_id: 1610612747,
                    home_team_abbreviation: "GSW",
                    away_team_abbreviation: "LAL",
                    home_score: 120,
                    away_score: 110,
                    score_margin: 10,
                    arena_city: "San Francisco",
                    lead_highlight: "Stephen Curry 38, LeBron James 35",
                  },
                ],
          meta: { total: empty ? 0 : 1, limit: 10, offset: 0 },
        });
      }

      return json({ data: [] });
    };
  }, options);
}

/** Every /api/v1 URL the page has requested so far, in order. */
export async function apiCalls(page: Page): Promise<string[]> {
  return page.evaluate(
    () => (window as unknown as { __API_CALLS__?: string[] }).__API_CALLS__ ?? []
  );
}

/** Wait until some request carried `fragment`, then return the matching URLs. */
export async function waitForApiCall(page: Page, fragment: string): Promise<string[]> {
  await expect
    .poll(async () => (await apiCalls(page)).filter((url) => url.includes(fragment)).length)
    .toBeGreaterThan(0);
  return (await apiCalls(page)).filter((url) => url.includes(fragment));
}

/** The most recent /api/v1 URL containing `fragment`, or undefined. */
export async function lastApiCall(page: Page, fragment: string): Promise<string | undefined> {
  const calls = await apiCalls(page);
  return calls.filter((url) => url.includes(fragment)).at(-1);
}

export function primaryNav(page: Page) {
  return page.getByRole("navigation", { name: "Primary" });
}

export async function expectPrimaryNav(page: Page) {
  const nav = primaryNav(page);
  for (const label of PRIMARY_NAV) {
    await expect(nav.getByRole("link", { name: label })).toBeVisible();
  }
}

export async function expectNo2010Range(page: Page) {
  await expect(page.getByText(/2010-11/)).toHaveCount(0);
  await expect(page.getByText(/since 2010-11/i)).toHaveCount(0);
}

/**
 * Answer every play-by-play request with these events instead of the default
 * fixture. Call after `mockApi`: init scripts run in order, so this wraps its fetch.
 */
export async function mockPlayByPlay(page: Page, events: unknown[]) {
  await page.addInitScript((rows: unknown[]) => {
    const inner = window.fetch;
    window.fetch = async (input, init) => {
      const url = input instanceof Request ? input.url : String(input);
      if (!url.includes("/play-by-play")) return inner(input, init);
      return new Response(
        JSON.stringify({ data: rows, meta: { total: rows.length, limit: rows.length, offset: 0 } }),
        { status: 200, headers: { "Content-Type": "application/json" } }
      );
    };
  }, events);
}

/**
 * Opens a server-rendered page and fails on any hydration mismatch. React
 * throws a failed hydration as an uncaught error and logs attribute mismatches
 * to the console, so both are watched.
 */
export async function expectCleanHydration(page: Page, path: string, visibleText: string) {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  page.on("console", (message) => {
    if (message.type() === "error") errors.push(message.text());
  });
  await page.goto(path);
  await expect(page.getByText(visibleText).first()).toBeVisible();
  // Give hydration and the client queries a moment to report.
  await page.waitForLoadState("networkidle");
  expect(errors.filter((text) => /hydrat|did not match/i.test(text))).toEqual([]);
}

/** The page names its preview image, and the image route serves a PNG of the right size. */
export async function expectPreviewImage(request: APIRequestContext, path: string) {
  const html = await (await request.get(path)).text();
  expect(html).toMatch(
    new RegExp(`<meta property="og:image" content="[^"]*${path}/opengraph-image`)
  );
  expect(html).toContain('<meta property="og:image:width" content="1200"/>');
  expect(html).toContain('<meta name="twitter:card" content="summary_large_image"/>');

  const image = await request.get(`${path}/opengraph-image`);
  expect(image.status()).toBe(200);
  expect(image.headers()["content-type"]).toBe("image/png");
  const png = await image.body();
  // The PNG signature, then the IHDR chunk's width and height.
  expect(png.subarray(1, 4).toString()).toBe("PNG");
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1200, 630]);
}
