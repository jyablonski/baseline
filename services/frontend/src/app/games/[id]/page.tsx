import { HydrationBoundary } from "@tanstack/react-query";
import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { GameView } from "@/components/games/game-view";
import { loadGame } from "@/lib/item-pages";
import { gameMetadata } from "@/lib/seo";

/**
 * Rendered on the server without the visitor's session, so the HTML is the
 * signed-out view (Eastern times, no pick) that crawlers and link previews
 * read; the client then fills in the account's picks and time zone. Reading
 * the session here would make every render per-visitor and uncachable.
 *
 * No loading.tsx on purpose: a loading boundary starts streaming before this
 * runs, and a missing game would then answer 200 instead of 404.
 */

export async function generateMetadata(props: PageProps<"/games/[id]">): Promise<Metadata> {
  const loaded = await loadGame((await props.params).id);
  // Missing or unseeded: the Games section title from the layout stands.
  return loaded.kind === "found" ? gameMetadata(loaded.item) : {};
}

export default async function GamePage(props: PageProps<"/games/[id]">) {
  const { id } = await props.params;
  const loaded = await loadGame(id);
  if (loaded.kind === "missing") notFound();
  return (
    <HydrationBoundary state={loaded.kind === "found" ? loaded.seeded : undefined}>
      <GameView gameId={id} />
    </HydrationBoundary>
  );
}
