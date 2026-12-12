/** The games a view covers: the whole Regular Season so far, or the newest 10. */
export type GamesWindow = "season" | "last_10";

export const GAMES_WINDOWS: { value: GamesWindow; label: string }[] = [
  { value: "season", label: "Season" },
  { value: "last_10", label: "Last 10" },
];
