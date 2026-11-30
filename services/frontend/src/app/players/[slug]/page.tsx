import { HydrationBoundary } from "@tanstack/react-query";
import type { Metadata } from "next";
import { notFound, permanentRedirect } from "next/navigation";

import { PlayerView } from "@/components/players/player-view";
import { loadPlayer } from "@/lib/item-pages";
import { decodeRouteSlug, toSearchParams, withQuery } from "@/lib/nav";
import { playerMetadata } from "@/lib/seo";

/**
 * Rendered on the server without the visitor's session, like the game page
 * (see app/games/[id]/page.tsx): signed-out HTML for crawlers and link
 * previews, filled in by the client. No loading.tsx, so a missing player is a
 * real 404.
 */

async function read(props: PageProps<"/players/[slug]">) {
  const [{ slug }, query] = await Promise.all([props.params, props.searchParams]);
  const routeSlug = decodeRouteSlug(slug);
  return { routeSlug, params: toSearchParams(query), loaded: await loadPlayer(routeSlug) };
}

export async function generateMetadata(props: PageProps<"/players/[slug]">): Promise<Metadata> {
  const { loaded } = await read(props);
  // Missing or unseeded: the Players section title from the layout stands.
  return loaded.kind === "found" ? playerMetadata(loaded.item) : {};
}

export default async function PlayerPage(props: PageProps<"/players/[slug]">) {
  const { routeSlug, params, loaded } = await read(props);
  if (loaded.kind === "missing") notFound();
  // A slug that only matches loosely ("Stephen-Curry") goes to the canonical one.
  if (loaded.path && `/players/${routeSlug}` !== loaded.path) {
    // Next sends the target as is, and a raw "ć" is not a valid Location header.
    permanentRedirect(withQuery(encodeURI(loaded.path), params));
  }
  return (
    <HydrationBoundary state={loaded.kind === "found" ? loaded.seeded : undefined}>
      <PlayerView slug={routeSlug} />
    </HydrationBoundary>
  );
}
