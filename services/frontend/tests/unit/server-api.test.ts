// @vitest-environment node
// The node environment has no `window`, which is what a server render sees.
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ApiClientError } from "@/lib/api";
import {
  ITEM_REVALIDATE_SECONDS,
  SERVER_TIMEOUT_MS,
  SLUG_REVALIDATE_SECONDS,
  getGame,
  getPlayer,
  getTeam,
  listSeasons,
  logServerFallback,
  listTeams,
  resolvePlayer,
  seedQueries,
} from "@/lib/server-api";

type FetchMock = (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>;
const fetchMock = vi.fn<FetchMock>();

function jsonResponse(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

function lastCall() {
  const [url, init] = fetchMock.mock.calls.at(-1) as [string, RequestInit];
  return { url, init };
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("NEXT_PUBLIC_API_URL", "https://baseline.example");
  vi.stubEnv("INTERNAL_API_URL", "http://api:8000");
});

afterEach(() => {
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

describe("server api", () => {
  it("calls the internal API with the item cache window", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ data: { game_id: "g1" } }));
    await expect(getGame("g1")).resolves.toEqual({ game_id: "g1" });
    expect(lastCall().url).toBe("http://api:8000/api/v1/games/g1");
    expect(lastCall().init.next).toEqual({ revalidate: ITEM_REVALIDATE_SECONDS });

    fetchMock.mockResolvedValueOnce(jsonResponse({ data: { player_id: "p1" } }));
    await expect(getPlayer("p1")).resolves.toEqual({ player_id: "p1" });
    expect(lastCall().url).toBe("http://api:8000/api/v1/players/p1");

    fetchMock.mockResolvedValueOnce(jsonResponse({ data: { team_id: "t1" } }));
    await expect(getTeam("t1", "2026-27")).resolves.toEqual({ team_id: "t1" });
    expect(lastCall().url).toBe("http://api:8000/api/v1/teams/t1?season=2026-27");
    expect(lastCall().init.next).toEqual({ revalidate: ITEM_REVALIDATE_SECONDS });
  });

  it("gives up on a hung API after the server timeout, with a fresh signal each call", async () => {
    // AbortSignal.timeout runs on Node's own timers, which fake timers don't drive.
    const timeout = vi.spyOn(AbortSignal, "timeout");
    try {
      fetchMock.mockImplementation(async () => jsonResponse({ data: { game_id: "g1" } }));
      await getGame("g1");
      const first = lastCall().init.signal;
      await getGame("g2");
      expect(timeout).toHaveBeenCalledWith(SERVER_TIMEOUT_MS);
      expect(lastCall().init.signal).not.toBe(first);
    } finally {
      timeout.mockRestore();
    }
  });

  it("falls back to the public origin without an internal URL", async () => {
    vi.stubEnv("INTERNAL_API_URL", "");
    fetchMock.mockResolvedValueOnce(jsonResponse({ data: { game_id: "g1" } }));
    await getGame("g1");
    expect(lastCall().url).toBe("https://baseline.example/api/v1/games/g1");
  });

  it("returns null for a missing or malformed id, and rethrows anything else", async () => {
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "Game not found" }, 404));
    await expect(getGame("missing")).resolves.toBeNull();

    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "bad uuid" }, 422));
    await expect(getPlayer("not-a-uuid")).resolves.toBeNull();

    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "boom" }, 500));
    const failure = getTeam("t1");
    await expect(failure).rejects.toBeInstanceOf(ApiClientError);
    await expect(failure).rejects.toMatchObject({ status: 500 });
  });

  it("lists every team for a day at a time", async () => {
    const teams = {
      data: [
        { team_id: "t-gsw", team_name: "Golden State Warriors", abbreviation: "GSW" },
        { team_id: "t-lal", team_name: "Los Angeles Lakers", abbreviation: "LAL" },
      ],
      meta: { total: 2, limit: 2, offset: 0 },
    };
    fetchMock.mockImplementation(async () => jsonResponse(teams));

    await expect(listTeams()).resolves.toEqual(teams);
    expect(lastCall().url).toBe("http://api:8000/api/v1/teams");
    expect(lastCall().init.next).toEqual({ revalidate: SLUG_REVALIDATE_SECONDS });
  });

  it("resolves a player slug through the search, caching it for a day", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({
        data: [
          { player_id: "p1", full_name: "Stephen Curry" },
          { player_id: "p2", full_name: "Seth Curry" },
        ],
        meta: { total: 2, limit: 100, offset: 0 },
      })
    );
    await expect(resolvePlayer("stephen-curry")).resolves.toMatchObject({ player_id: "p1" });
    expect(lastCall().url).toContain("http://api:8000/api/v1/players?search=curry");
    expect(lastCall().init.next).toEqual({ revalidate: SLUG_REVALIDATE_SECONDS });
  });

  it("lists seasons on the item window", async () => {
    fetchMock.mockResolvedValueOnce(
      jsonResponse({ data: [{ season: "2026-27" }], meta: { total: 1, limit: 1, offset: 0 } })
    );
    await expect(listSeasons()).resolves.toMatchObject({ data: [{ season: "2026-27" }] });
    expect(lastCall().url).toBe("http://api:8000/api/v1/seasons");
    expect(lastCall().init.next).toEqual({ revalidate: ITEM_REVALIDATE_SECONDS });
  });

  it("seeds query state under the exact keys given", () => {
    const state = seedQueries([
      [["game", "g1"], { game_id: "g1" }],
      [["teams"], { data: [] }],
    ]);
    expect(state.queries.map((query) => [query.queryKey, query.state.data])).toEqual([
      [["game", "g1"], { game_id: "g1" }],
      [["teams"], { data: [] }],
    ]);
  });

  it("logs a fallback with the reason, not the stack", () => {
    const log = vi.spyOn(console, "error").mockImplementation(() => {});
    try {
      logServerFallback("Game g1", new ApiClientError("Service unavailable", 503));
      logServerFallback("Team gsw", "socket hang up");
      expect(log.mock.calls).toEqual([
        ["Game g1: server fetch failed, loading it in the browser: Service unavailable"],
        ["Team gsw: server fetch failed, loading it in the browser: socket hang up"],
      ]);
    } finally {
      log.mockRestore();
    }
  });
});
