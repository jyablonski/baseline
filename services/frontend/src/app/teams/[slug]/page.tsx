import { HydrationBoundary } from "@tanstack/react-query";
import type { Metadata } from "next";
import { notFound, permanentRedirect } from "next/navigation";

import { TeamView } from "@/components/teams/team-view";
import { loadTeam } from "@/lib/item-pages";
import { decodeRouteSlug, toSearchParams, withQuery } from "@/lib/nav";
import { teamMetadata } from "@/lib/seo";
import { parseTeamTab } from "@/lib/team-page";

/**
 * Rendered on the server without the visitor's session, like the game page
 * (see app/games/[id]/page.tsx): signed-out HTML for crawlers and link
 * previews, filled in by the client. No loading.tsx, so a missing team is a
 * real 404.
 */

async function read(props: PageProps<"/teams/[slug]">) {
  const [{ slug }, query] = await Promise.all([props.params, props.searchParams]);
  const params = toSearchParams(query);
  const routeSlug = decodeRouteSlug(slug);
  return { routeSlug, params, loaded: await loadTeam(routeSlug, params.get("season") ?? "") };
}

export async function generateMetadata(props: PageProps<"/teams/[slug]">): Promise<Metadata> {
  const { params, loaded } = await read(props);
  // Missing or unseeded: the Teams section title from the layout stands.
  return loaded.kind === "found" ? teamMetadata(loaded.item, parseTeamTab(params.get("tab"))) : {};
}

export default async function TeamPage(props: PageProps<"/teams/[slug]">) {
  const { routeSlug, params, loaded } = await read(props);
  if (loaded.kind === "missing") notFound();
  // "gsw" and other spellings go to the full-name slug, keeping the query.
  if (loaded.path && `/teams/${routeSlug}` !== loaded.path) {
    // Next sends the target as is, and a raw "ć" is not a valid Location header.
    permanentRedirect(withQuery(encodeURI(loaded.path), params));
  }
  return (
    <HydrationBoundary state={loaded.kind === "found" ? loaded.seeded : undefined}>
      <TeamView slug={routeSlug} />
    </HydrationBoundary>
  );
}
