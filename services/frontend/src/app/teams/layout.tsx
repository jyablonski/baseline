import type { Metadata } from "next";

// Re-declare the root template: a plain string title here would otherwise drop it
// for child segments like /teams/[slug].
export const metadata: Metadata = {
  title: { default: "Teams", template: "%s — Baseline" },
};

export default function TeamsLayout({ children }: { children: React.ReactNode }) {
  return children;
}
