import type { Metadata } from "next";

// Re-declare the root template: a plain string title here would otherwise drop it
// for child segments like /games/[id].
export const metadata: Metadata = {
  title: { default: "Games", template: "%s — Baseline" },
};

export default function GamesLayout({ children }: { children: React.ReactNode }) {
  return children;
}
