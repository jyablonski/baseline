import { cache } from "react";

import { ApiClientError } from "@/lib/api";
import { findTeamBySlug, playerHref, resolveSeason, teamHref } from "@/lib/nav";
import {
  getGame,
  getPlayer,
  getTeam,
  listSeasons,
  listTeams,
  logServerFallback,
  resolvePlayer,
  seedQueries,
} from "@/lib/server-api";
import type { GameDetail, PlayerDetail, TeamDetail } from "@/lib/types";

/**
 * What the game, player and team pages and their preview images load on the
 * server. Each loader is wrapped in React's `cache`, so the metadata, the page
 * and the image share one fetch and log a failure once per request.
 *
 * - `missing`: the API says it doesn't exist, so the page is a 404.
 * - `unseeded`: the page renders anyway and the browser loads it, the way it
 *   did before pages rendered on the server. The API failed (logged), or for a
 *   player two share the name and the view says so. `path` is the canonical
 *   address once the slug resolved, so a loose slug still redirects.
 * - `found`: the item, its canonical address, and the query state to seed.
 */
export type Loaded<T> =
  | { kind: "missing" }
  | { kind: "unseeded"; path: string | null }
  | { kind: "found"; path: string; item: T; seeded: ReturnType<typeof seedQueries> };

function unseeded<T>(what: string, path: string | null, error: unknown): Loaded<T> {
  logServerFallback(what, error);
  return { kind: "unseeded", path };
}

export const loadGame = cache(async (gameId: string): Promise<Loaded<GameDetail>> => {
  const path = `/games/${gameId}`;
  let game;
  try {
    game = await getGame(gameId);
  } catch (error) {
    return unseeded(`Game ${gameId}`, path, error);
  }
  if (!game) return { kind: "missing" };
  return { kind: "found", path, item: game, seeded: seedQueries([[["game", gameId], game]]) };
});

/** `requestedSeason` is `?season=`; the season shown is picked as `useSeason` picks it. */
export const loadTeam = cache(
  async (slug: string, requestedSeason: string): Promise<Loaded<TeamDetail>> => {
    let teams, seasons;
    try {
      [teams, seasons] = await Promise.all([listTeams(), listSeasons()]);
    } catch (error) {
      return unseeded(`Team ${slug}`, null, error);
    }
    const summary = findTeamBySlug(teams.data, slug);
    if (!summary) return { kind: "missing" };
    const path = teamHref(summary.team_name);

    // The same season and team id the view keys its queries on.
    const season = resolveSeason(
      requestedSeason,
      seasons.data.map((item) => item.season)
    );
    const teamId = String(summary.team_id);
    let team;
    try {
      team = await getTeam(teamId, season || undefined);
    } catch (error) {
      return unseeded(`Team ${slug}`, path, error);
    }
    if (!team) return { kind: "missing" };
    const seeded = seedQueries([
      [["seasons"], seasons],
      [["teams"], teams],
      [["team", teamId, season], team],
    ]);
    return { kind: "found", path, item: team, seeded };
  }
);

export const loadPlayer = cache(async (slug: string): Promise<Loaded<PlayerDetail>> => {
  let summary;
  try {
    summary = await resolvePlayer(slug);
  } catch (error) {
    if (error instanceof ApiClientError && error.status === 409) {
      return { kind: "unseeded", path: null };
    }
    return unseeded(`Player ${slug}`, null, error);
  }
  if (!summary) return { kind: "missing" };
  const path = playerHref(summary.full_name);

  let player;
  try {
    player = await getPlayer(summary.player_id);
  } catch (error) {
    return unseeded(`Player ${slug}`, path, error);
  }
  if (!player) return { kind: "missing" };
  const seeded = seedQueries([
    [["player-by-slug", slug], summary],
    [["player", summary.player_id], player],
  ]);
  return { kind: "found", path, item: player, seeded };
});
