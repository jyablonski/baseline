import { readFile } from "node:fs/promises";
import { join } from "node:path";
import type { ReactElement } from "react";
import { ImageResponse } from "next/og";

/** Open Graph's recommended size; the cards in components/og are drawn for it. */
export const OG_SIZE = { width: 1200, height: 630 };
export const OG_CONTENT_TYPE = "image/png";

// The site's own face. next/og bundles only Geist Regular, which has no bold.
// Read from src/ via process.cwd() so Next's output tracing copies the files
// into the standalone build the runtime image ships.
const FONT_DIR = join(process.cwd(), "src/assets/fonts");

let fonts: Promise<{ name: string; data: Buffer; weight: 400 | 600; style: "normal" }[]> | null =
  null;

/** Read once per server process: every preview reuses the same two files. */
function loadFonts() {
  fonts ??= Promise.all([
    readFile(join(FONT_DIR, "IBMPlexSans-Regular.ttf")),
    readFile(join(FONT_DIR, "IBMPlexSans-SemiBold.ttf")),
  ])
    .then(([regular, semibold]) => [
      { name: "IBM Plex Sans", data: regular, weight: 400 as const, style: "normal" as const },
      { name: "IBM Plex Sans", data: semibold, weight: 600 as const, style: "normal" as const },
    ])
    .catch((error: unknown) => {
      // Don't keep a failed read: the next preview tries again.
      fonts = null;
      throw error;
    });
  return fonts;
}

/** A preview PNG of one card. */
export async function ogImage(card: ReactElement) {
  return new ImageResponse(card, { ...OG_SIZE, fonts: await loadFonts() });
}
