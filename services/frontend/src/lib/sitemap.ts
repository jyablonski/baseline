import type { MetadataRoute } from "next";

import { api } from "@/lib/api";
import { isoDateET } from "@/lib/format";
import { playerHref, teamHref } from "@/lib/nav";
import { SITE_URL } from "@/lib/site";
import type { PaginatedResponse } from "@/lib/types";

const PUBLIC_PATHS = [
  "/",
  "/games",
  "/players",
  "/teams",
  "/social",
  "/ask",
  "/about",
  "/data",
  "/privacy",
  "/terms",
];

/** The API's largest page for every list the sitemap reads. */
const PAGE_SIZE = 100;

/** The lists change a few times a day at most, and crawlers fetch the sitemap rarely. */
export const SITEMAP_REVALIDATE_SECONDS = 3_600;

// Longer than an item page's 3 seconds: nobody is waiting on a click here,
// and the player and game lists are the heaviest reads.
const SITEMAP_TIMEOUT_MS = 10_000;

const list = (): RequestInit => ({
  next: { revalidate: SITEMAP_REVALIDATE_SECONDS },
  signal: AbortSignal.timeout(SITEMAP_TIMEOUT_MS),
});

/**
 * Every row of a paged list, one page at a time: these are the API's heaviest
 * reads, and four lists paged in parallel would send it about 20 at once.
 */
async function allPages<T>(
  load: (page: { limit: number; offset: number }) => Promise<PaginatedResponse<T>>
) {
  const rows: T[] = [];
  for (let offset = 0; ; offset += PAGE_SIZE) {
    const page = await load({ limit: PAGE_SIZE, offset });
    rows.push(...page.data);
    if (page.data.length === 0 || offset + PAGE_SIZE >= page.meta.total) return rows;
  }
}

type Entry = MetadataRoute.Sitemap[number];
const entry = (path: string, lastModified?: string): Entry =>
  lastModified ? { url: `${SITE_URL}${path}`, lastModified } : { url: `${SITE_URL}${path}` };

async function teamEntries() {
  const teams = await api.listTeams({}, list());
  return teams.data.map((team) => entry(teamHref(team.team_name)));
}

async function playerEntries() {
  const players = await allPages((page) =>
    api.searchPlayers("", { active: true, sort: "name", ...page }, list())
  );
  return players.map((player) => entry(playerHref(player.full_name)));
}

/** The season's finals, dated by their game date. */
async function finalEntries() {
  const games = await allPages((page) => api.listGames(page, list()));
  return games.map((game) => entry(`/games/${game.game_id}`, game.game_date));
}

/**
 * Games still to play: undated, since their odds and injuries change daily.
 * From today in Eastern time: the API's default "today" is its own UTC date,
 * which from 7 p.m. ET drops tonight's games before any of them is final.
 */
async function upcomingEntries() {
  const fromDate = isoDateET();
  const games = await allPages((page) =>
    api.listSchedule({ from_date: fromDate, ...page }, list())
  );
  return games.map((game) => entry(`/games/${game.game_id}`));
}

/**
 * The fixed pages, then every team, active player and game of the season. A
 * list the API can't serve is left out (and logged) rather than failing the
 * whole file; the sitemap renders per request, so the next fetch tries again.
 */
export async function buildSitemap(): Promise<MetadataRoute.Sitemap> {
  const sections = [
    ["teams", teamEntries()],
    ["players", playerEntries()],
    ["finals", finalEntries()],
    ["schedule", upcomingEntries()],
  ] as const;
  // allSettled, not one await at a time: a later list failing while an earlier
  // one loads would otherwise be an unhandled rejection.
  const results = await Promise.allSettled(sections.map(([, load]) => load));
  const entries = PUBLIC_PATHS.map((path) => entry(path));
  results.forEach((result, index) => {
    if (result.status === "fulfilled") {
      entries.push(...result.value);
      return;
    }
    const reason = result.reason instanceof Error ? result.reason.message : String(result.reason);
    console.error(`Sitemap: the ${sections[index][0]} list failed, leaving it out: ${reason}`);
  });

  // One entry per address, keeping the first, so a game in both lists (the
  // day it goes final) keeps its dated entry. Offsets can also shift while a
  // list is paged, and two players who share a name share a slug.
  const seen = new Set<string>();
  return entries.filter((item) => {
    if (seen.has(item.url)) return false;
    seen.add(item.url);
    return true;
  });
}
