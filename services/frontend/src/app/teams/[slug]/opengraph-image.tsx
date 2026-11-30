import { notFound } from "next/navigation";

import { FallbackCard, TeamCard } from "@/components/og/cards";
import { loadTeam } from "@/lib/item-pages";
import { decodeRouteSlug } from "@/lib/nav";
import { OG_CONTENT_TYPE, OG_SIZE, ogImage } from "@/lib/og";

export const alt = "The team's record and where it stands in its conference";
export const size = OG_SIZE;
export const contentType = OG_CONTENT_TYPE;

// Rendered on first request, then reused for a minute: drawing a PNG is the
// costly part, and one shared link brings a burst of unfurlers. Next needs a
// literal here; it matches ITEM_REVALIDATE_SECONDS in lib/server-api.ts.
export const revalidate = 60;
export async function generateStaticParams() {
  return [];
}

// Image routes get no searchParams, so this is always the season `useSeason` defaults to.
export default async function Image(props: { params: Promise<{ slug: string }> }) {
  const loaded = await loadTeam(decodeRouteSlug((await props.params).slug), "");
  // Its page is a 404 with no image tag, so only junk asks for this. Next still
  // caches the 404, but as a few bytes rather than a drawn 50 KB card.
  if (loaded.kind === "missing") notFound();
  return ogImage(
    loaded.kind === "found" ? <TeamCard team={loaded.item} /> : <FallbackCard title="Teams" />
  );
}
