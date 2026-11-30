// @vitest-environment node
// The node environment has no `window`, which is what a server render sees.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { loadGame, loadPlayer, loadTeam } from "@/lib/item-pages";

type Route = [status: number, body: unknown];
let routes: Record<string, Route> = {};

function jsonResponse([status, body]: Route) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

const page = (data: unknown[]): Route => [
  200,
  { data, meta: { total: data.length, limit: 100, offset: 0 } },
];

const TEAMS = page([
  { team_id: "t-sac", team_name: "Sacramento Kings", abbreviation: "SAC" },
  { team_id: "t-gsw", team_name: "Golden State Warriors", abbreviation: "GSW" },
]);
const SEASONS = page([{ season: "2026-27" }, { season: "2025-26" }]);
const KINGS = { team_id: "t-sac", team_name: "Sacramento Kings" };
const SABONIS = { player_id: "p-1", full_name: "Domantas Sabonis" };

beforeEach(() => {
  routes = {};
  vi.stubEnv("INTERNAL_API_URL", "http://api:8000");
  // Keyed by path and query, as the server render asks for them.
  vi.stubGlobal(
    "fetch",
    vi.fn(async (input: RequestInfo | URL) => {
      const url = new URL(String(input));
      return jsonResponse(routes[`${url.pathname}${url.search}`] ?? [503, { detail: "down" }]);
    })
  );
  vi.spyOn(console, "error").mockImplementation(() => {});
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

function logged() {
  return vi.mocked(console.error).mock.calls.map(([line]) => line);
}

describe("loadGame", () => {
  it("finds a game and seeds its query", async () => {
    routes["/api/v1/games/g1"] = [200, { data: { game_id: "g1" } }];
    const loaded = await loadGame("g1");
    expect(loaded).toMatchObject({ kind: "found", path: "/games/g1", item: { game_id: "g1" } });
    if (loaded.kind !== "found") throw new Error("not found");
    expect(loaded.seeded.queries.map((query) => query.queryKey)).toEqual([["game", "g1"]]);
  });

  it("is missing on a 404 and unseeded, with a log line, when the API fails", async () => {
    routes["/api/v1/games/gone"] = [404, { detail: "Game not found" }];
    await expect(loadGame("gone")).resolves.toEqual({ kind: "missing" });

    await expect(loadGame("g2")).resolves.toEqual({ kind: "unseeded", path: "/games/g2" });
    expect(logged()).toEqual(["Game g2: server fetch failed, loading it in the browser: down"]);
  });
});

describe("loadTeam", () => {
  beforeEach(() => {
    routes["/api/v1/teams"] = TEAMS;
    routes["/api/v1/seasons"] = SEASONS;
  });

  it("resolves the slug, picks the season as useSeason does, and seeds all three queries", async () => {
    routes["/api/v1/teams/t-sac?season=2026-27"] = [200, { data: KINGS }];
    const loaded = await loadTeam("sac", "2019-20");
    expect(loaded).toMatchObject({ kind: "found", path: "/teams/sacramento-kings", item: KINGS });
    if (loaded.kind !== "found") throw new Error("not found");
    expect(loaded.seeded.queries.map((query) => query.queryKey)).toEqual([
      ["seasons"],
      ["teams"],
      ["team", "t-sac", "2026-27"],
    ]);
  });

  it("keeps a requested season that is loaded", async () => {
    routes["/api/v1/teams/t-sac?season=2025-26"] = [200, { data: KINGS }];
    await expect(loadTeam("sacramento-kings", "2025-26")).resolves.toMatchObject({
      kind: "found",
    });
  });

  it("is missing for an unknown slug or a team the API no longer has", async () => {
    await expect(loadTeam("seattle-supersonics", "")).resolves.toEqual({ kind: "missing" });
    routes["/api/v1/teams/t-gsw?season=2026-27"] = [404, { detail: "Team not found" }];
    await expect(loadTeam("golden-state-warriors", "")).resolves.toEqual({ kind: "missing" });
  });

  it("is unseeded when the lists fail, and keeps the address when only the team does", async () => {
    await expect(loadTeam("sacramento-kings", "")).resolves.toEqual({
      kind: "unseeded",
      path: "/teams/sacramento-kings",
    });
    routes["/api/v1/teams"] = [503, { detail: "lists down" }];
    await expect(loadTeam("gsw", "")).resolves.toEqual({ kind: "unseeded", path: null });
    expect(logged()).toHaveLength(2);
  });
});

describe("loadPlayer", () => {
  const search = (token: string) => `/api/v1/players?search=${token}&sort=name&limit=100&offset=0`;

  it("resolves the slug and seeds the lookup and the player", async () => {
    routes[search("sabonis")] = page([SABONIS]);
    routes["/api/v1/players/p-1"] = [200, { data: SABONIS }];
    const loaded = await loadPlayer("domantas-sabonis");
    expect(loaded).toMatchObject({
      kind: "found",
      path: "/players/domantas-sabonis",
      item: SABONIS,
    });
    if (loaded.kind !== "found") throw new Error("not found");
    expect(loaded.seeded.queries.map((query) => query.queryKey)).toEqual([
      ["player-by-slug", "domantas-sabonis"],
      ["player", "p-1"],
    ]);
  });

  it("finds an accented name from its plain spelling, at the accented address", async () => {
    const jokic = { player_id: "p-9", full_name: "Nikola Jokić" };
    routes[search("jokic")] = page([jokic]);
    routes["/api/v1/players/p-9"] = [200, { data: jokic }];
    await expect(loadPlayer("nikola-jokic")).resolves.toMatchObject({
      kind: "found",
      path: "/players/nikola-jokić",
    });
  });

  it("is missing when nobody has the name or the player is gone", async () => {
    routes[search("nobody")] = page([]);
    await expect(loadPlayer("nobody")).resolves.toEqual({ kind: "missing" });
    routes[search("sabonis")] = page([SABONIS]);
    routes["/api/v1/players/p-1"] = [404, { detail: "Player not found" }];
    await expect(loadPlayer("domantas-sabonis")).resolves.toEqual({ kind: "missing" });
  });

  it("renders unseeded, without a log line, when two players share the name", async () => {
    routes[search("williams")] = page([
      { player_id: "p-2", full_name: "Jalen Williams" },
      { player_id: "p-3", full_name: "Jalen Williams" },
    ]);
    await expect(loadPlayer("jalen-williams")).resolves.toEqual({ kind: "unseeded", path: null });
    expect(logged()).toEqual([]);
  });

  it("is unseeded, with a log line, when the search or the player fails", async () => {
    await expect(loadPlayer("domantas-sabonis")).resolves.toEqual({
      kind: "unseeded",
      path: null,
    });
    routes[search("sabonis")] = page([SABONIS]);
    await expect(loadPlayer("domantas-sabonis")).resolves.toEqual({
      kind: "unseeded",
      path: "/players/domantas-sabonis",
    });
    expect(logged()).toHaveLength(2);
  });
});
