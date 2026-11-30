// @vitest-environment node
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { SITE_URL } from "@/lib/site";
import { buildSitemap, SITEMAP_REVALIDATE_SECONDS } from "@/lib/sitemap";

type Route = [status: number, body: unknown];
let routes: Record<string, Route> = {};

const page = (data: unknown[], total = data.length, offset = 0): Route => [
  200,
  { data, meta: { total, limit: 100, offset } },
];

const players = (from: number, count: number) =>
  Array.from({ length: count }, (_, index) => ({
    player_id: `p-${from + index}`,
    full_name: `Player ${from + index}`,
  }));

const PLAYERS = (offset: number) =>
  `/api/v1/players?active=true&sort=name&limit=100&offset=${offset}`;
const GAMES = (offset: number) => `/api/v1/games?limit=100&offset=${offset}`;
// 00:30 UTC on the 30th is still the 29th in Eastern time.
const NOW = new Date("2026-11-30T00:30:00Z");
const SCHEDULE = (offset: number) =>
  `/api/v1/schedule?from_date=2026-11-29&limit=100&offset=${offset}`;

beforeEach(() => {
  vi.useFakeTimers({ now: NOW, toFake: ["Date"] });
  routes = {};
  vi.stubEnv("INTERNAL_API_URL", "http://api:8000");
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input));
      const [status, body] = routes[`${url.pathname}${url.search}`] ?? [503, { detail: "down" }];
      return new Response(JSON.stringify(body), {
        status,
        headers: { "Content-Type": "application/json" },
      });
    })
  );
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

const paths = (entries: { url: string }[]) =>
  entries.map((item) => item.url.slice(SITE_URL.length));

describe("buildSitemap", () => {
  it("lists the fixed pages, every team, every active player and every game", async () => {
    routes["/api/v1/teams"] = page([{ team_id: "t-sac", team_name: "Sacramento Kings" }]);
    routes[PLAYERS(0)] = page(players(0, 100), 150);
    routes[PLAYERS(100)] = page(players(100, 50), 150, 100);
    routes[GAMES(0)] = page([{ game_id: "g-final", game_date: "2026-11-28" }]);
    routes[SCHEDULE(0)] = page([{ game_id: "g-next", game_date: "2026-11-30" }]);

    const entries = await buildSitemap();
    const listed = paths(entries);
    expect(listed.slice(0, 3)).toEqual(["/", "/games", "/players"]);
    expect(listed).toContain("/teams/sacramento-kings");
    expect(listed).toContain("/players/player-0");
    expect(listed).toContain("/players/player-149");
    expect(listed.filter((path) => path.startsWith("/players/"))).toHaveLength(150);
    expect(entries).toContainEqual({
      url: `${SITE_URL}/games/g-final`,
      lastModified: "2026-11-28",
    });
    // Upcoming games change daily, so they carry no date.
    expect(entries).toContainEqual({ url: `${SITE_URL}/games/g-next` });
    expect(console.error).not.toHaveBeenCalled();
  });

  it("asks for the lists on the sitemap's hour-long data cache", async () => {
    await buildSitemap();
    const inits = vi.mocked(fetch).mock.calls.map(([, init]) => init as RequestInit);
    expect(inits.length).toBeGreaterThan(0);
    for (const init of inits) {
      expect(init).toMatchObject({ next: { revalidate: SITEMAP_REVALIDATE_SECONDS } });
    }
  });

  it("keeps one entry per address, the final one for a game that just finished", async () => {
    routes["/api/v1/teams"] = page([]);
    routes[PLAYERS(0)] = page([
      { player_id: "p-2", full_name: "Jalen Williams" },
      { player_id: "p-3", full_name: "Jalen Williams" },
    ]);
    routes[GAMES(0)] = page([{ game_id: "g1", game_date: "2026-11-28" }]);
    routes[SCHEDULE(0)] = page([{ game_id: "g1", game_date: "2026-11-28" }]);

    const entries = await buildSitemap();
    expect(paths(entries).filter((path) => path === "/players/jalen-williams")).toHaveLength(1);
    expect(entries.filter((item) => item.url.endsWith("/games/g1"))).toEqual([
      { url: `${SITE_URL}/games/g1`, lastModified: "2026-11-28" },
    ]);
  });

  it("leaves out, and logs, a list the API can't serve", async () => {
    routes["/api/v1/teams"] = page([{ team_id: "t-sac", team_name: "Sacramento Kings" }]);
    routes[GAMES(0)] = page([{ game_id: "g1", game_date: "2026-11-28" }]);

    const listed = paths(await buildSitemap());
    expect(listed).toContain("/about");
    expect(listed).toContain("/teams/sacramento-kings");
    expect(listed).toContain("/games/g1");
    expect(listed.some((path) => path.startsWith("/players/"))).toBe(false);
    expect(vi.mocked(console.error).mock.calls.map(([line]) => line)).toEqual([
      "Sitemap: the players list failed, leaving it out: down",
      "Sitemap: the schedule list failed, leaving it out: down",
    ]);
  });
});
