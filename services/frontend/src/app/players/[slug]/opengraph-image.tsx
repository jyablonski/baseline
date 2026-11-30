import { notFound } from "next/navigation";

import { FallbackCard, PlayerCard } from "@/components/og/cards";
import { loadPlayer } from "@/lib/item-pages";
import { decodeRouteSlug } from "@/lib/nav";
import { OG_CONTENT_TYPE, OG_SIZE, ogImage } from "@/lib/og";

export const alt = "The player's season averages";
export const size = OG_SIZE;
export const contentType = OG_CONTENT_TYPE;

// Rendered on first request, then reused for a minute: drawing a PNG is the
// costly part, and one shared link brings a burst of unfurlers. Next needs a
// literal here; it matches ITEM_REVALIDATE_SECONDS in lib/server-api.ts.
export const revalidate = 60;
export async function generateStaticParams() {
  return [];
}

export default async function Image(props: { params: Promise<{ slug: string }> }) {
  const loaded = await loadPlayer(decodeRouteSlug((await props.params).slug));
  // Its page is a 404 with no image tag, so only junk asks for this. Next still
  // caches the 404, but as a few bytes rather than a drawn 50 KB card.
  if (loaded.kind === "missing") notFound();
  return ogImage(
    loaded.kind === "found" ? <PlayerCard player={loaded.item} /> : <FallbackCard title="Players" />
  );
}
