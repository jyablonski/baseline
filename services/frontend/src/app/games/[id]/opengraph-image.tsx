import { notFound } from "next/navigation";

import { FallbackCard, GameCard } from "@/components/og/cards";
import { loadGame } from "@/lib/item-pages";
import { OG_CONTENT_TYPE, OG_SIZE, ogImage } from "@/lib/og";

export const alt = "The game's score once final, or its tip-off time and the model's call before";
export const size = OG_SIZE;
export const contentType = OG_CONTENT_TYPE;

// Rendered on first request, then reused for a minute: drawing a PNG is the
// costly part, and one shared link brings a burst of unfurlers. Next needs a
// literal here; it matches ITEM_REVALIDATE_SECONDS in lib/server-api.ts.
export const revalidate = 60;
export async function generateStaticParams() {
  return [];
}

export default async function Image(props: { params: Promise<{ id: string }> }) {
  const loaded = await loadGame((await props.params).id);
  // Its page is a 404 with no image tag, so only junk asks for this. Next still
  // caches the 404, but as a few bytes rather than a drawn 50 KB card.
  if (loaded.kind === "missing") notFound();
  return ogImage(
    loaded.kind === "found" ? <GameCard game={loaded.item} /> : <FallbackCard title="Games" />
  );
}
