import { QueryClient, dehydrate, type QueryKey } from "@tanstack/react-query";
import { cache } from "react";

import { ApiClientError, api } from "@/lib/api";

/**
 * Lookups for server renders of the game, player and team pages. Each is
 * wrapped in React's `cache` so `generateMetadata`, the page and its preview
 * image share one call per request, and passes `next.revalidate` so requests
 * reuse the answer for a while: there is no CDN in front of the site, so every
 * crawler and link-preview hit reaches the box.
 */

/** Seconds a render reuses a game, player or team before asking the API again. */
export const ITEM_REVALIDATE_SECONDS = 60;

/** A slug almost never changes which team or player it names, so it is resolved once a day. */
export const SLUG_REVALIDATE_SECONDS = 86_400;

/**
 * Far shorter than the browser's 15 seconds: these pages have no loading
 * state, so a hung API would leave a visitor's click showing nothing. Past it
 * the page renders without the item and the browser loads it instead.
 */
export const SERVER_TIMEOUT_MS = 3_000;

// A fresh signal per call: one made once at module load would already have fired.
const item = (): RequestInit => ({
  next: { revalidate: ITEM_REVALIDATE_SECONDS },
  signal: AbortSignal.timeout(SERVER_TIMEOUT_MS),
});
const slug = (): RequestInit => ({
  next: { revalidate: SLUG_REVALIDATE_SECONDS },
  signal: AbortSignal.timeout(SERVER_TIMEOUT_MS),
});

/**
 * Null when the API says the item does not exist. A malformed id is a 422
 * (the routes take UUIDs), which is the same thing to a visitor. Any other
 * failure is rethrown for the page to decide.
 */
async function orNotFound<T>(load: () => Promise<T>): Promise<T | null> {
  try {
    return await load();
  } catch (error) {
    if (error instanceof ApiClientError && (error.status === 404 || error.status === 422)) {
      return null;
    }
    throw error;
  }
}

export const getGame = cache((gameId: string) => orNotFound(() => api.getGame(gameId, item())));

export const getPlayer = cache((playerId: string) =>
  orNotFound(() => api.getPlayer(playerId, item()))
);

export const getTeam = cache((teamId: string, season?: string) =>
  orNotFound(() => api.getTeam(teamId, { season }, item()))
);

/**
 * The seasons `useSeason` picks from. On the item window, not the slug one: a
 * day-old list around the season rollover would seed a season the browser
 * then replaces, refetching the team.
 */
export const listSeasons = cache(() => api.listSeasons(item()));

/** Every team, as the team page's `["teams"]` query holds them. */
export const listTeams = cache(() => api.listTeams({}, slug()));

/**
 * The player a /players/ slug names, or null. Throws ApiClientError 409 when
 * two players share the name, as `findPlayerBySlug` does in the browser.
 */
export const resolvePlayer = cache((playerSlug: string) =>
  api.findPlayerBySlug(playerSlug, slug())
);

/**
 * What a server render fetched, as TanStack Query state for a
 * `HydrationBoundary`. Each key must be the exact key the client view's
 * `useQuery` uses, or the view fetches it again on mount.
 */
export function seedQueries(entries: [QueryKey, unknown][]) {
  const client = new QueryClient();
  for (const [key, data] of entries) client.setQueryData(key, data);
  return dehydrate(client);
}

/**
 * A server render that couldn't fetch its item still returns a working page,
 * so this log line is the only sign of it: without it a broken
 * INTERNAL_API_URL would only show up as generic titles in search results.
 */
export function logServerFallback(what: string, error: unknown) {
  const reason = error instanceof Error ? error.message : String(error);
  console.error(`${what}: server fetch failed, loading it in the browser: ${reason}`);
}
