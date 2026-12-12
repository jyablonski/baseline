import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const searchPlayers = vi.fn();
const listTeams = vi.fn();

vi.mock("next/navigation", () => ({
  usePathname: () => "/players",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn() }),
  useSearchParams: () => new URLSearchParams(),
}));

vi.mock("@/lib/api", () => ({
  api: {
    listSeasons: async () => ({
      data: [{ season: "2025-26" }],
      meta: { total: 1, limit: 1, offset: 0 },
    }),
    searchPlayers: (...args: unknown[]) => searchPlayers(...args),
    listTeams: (...args: unknown[]) => listTeams(...args),
    // The value plot has its own tests; an empty ladder renders nothing here.
    listPlayerValue: async () => ({ data: [], meta: { total: 0, limit: 1, offset: 0 } }),
  },
  queryErrorMessage: (error: unknown) => (error instanceof Error ? error.message : "error"),
}));

import PlayersPage from "@/app/players/page";
import { Providers } from "@/components/providers";

describe("players directory", () => {
  it("ranks by MVP, sorts teams A–Z, and keeps APG and Status apart", async () => {
    searchPlayers.mockResolvedValue({
      data: [
        {
          player_id: 2544,
          full_name: "LeBron James",
          position: "F",
          team_abbreviation: "LAL",
          is_active: true,
          career_games_played: 70,
          career_ppg: 21.3,
          career_rpg: 6.2,
          career_apg: 7.2,
          mvp_season: "2025-26",
          mvp_score: 23.6,
          mvp_rank: 4,
        },
      ],
      meta: { total: 1, limit: 25, offset: 0 },
    });
    listTeams.mockResolvedValue({
      data: [
        {
          team_id: 1610612764,
          abbreviation: "WAS",
          team_name: "Washington Wizards",
          conference: "East",
          division: "Southeast",
        },
        {
          team_id: 1610612738,
          abbreviation: "BOS",
          team_name: "Boston Celtics",
          conference: "East",
          division: "Atlantic",
        },
        {
          team_id: 1610612737,
          abbreviation: "ATL",
          team_name: "Atlanta Hawks",
          conference: "East",
          division: "Southeast",
        },
      ],
      meta: { total: 3, limit: 3, offset: 0 },
    });

    render(
      <Providers>
        <PlayersPage />
      </Providers>
    );

    await waitFor(() => {
      expect(searchPlayers).toHaveBeenCalledWith("", {
        team_id: undefined,
        season: "2025-26",
        sort: "mvp",
        limit: 10,
        offset: 0,
      });
    });
    // Waiting on the season means the directory is fetched once, not once without it.
    const directoryCalls = searchPlayers.mock.calls.filter(([, params]) => params.limit === 10);
    expect(directoryCalls).toHaveLength(1);
    expect(await screen.findByRole("columnheader", { name: "APG" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "MVP" })).toBeInTheDocument();
    expect(screen.getByText("23.6")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    // The MVP explanation lives with the plot above, not under the table.
    expect(screen.queryByText(/MVP is a custom metric/)).not.toBeInTheDocument();
    expect(screen.queryByText(/career/i)).not.toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "Status" })).toBeInTheDocument();
    expect(screen.getByText("7.2")).toBeInTheDocument();
    expect(screen.getByText("Active")).toBeInTheDocument();
    expect(screen.queryByText("7.2Active")).not.toBeInTheDocument();
    expect(screen.queryByText("APGSTATUS")).not.toBeInTheDocument();

    const teamSelect = await screen.findByRole("combobox");
    await waitFor(() => {
      expect(
        within(teamSelect)
          .getAllByRole("option")
          .map((option) => option.textContent)
      ).toEqual(["Team All", "ATL", "BOS", "WAS"]);
    });

    const sortGroup = screen.getByRole("group", { name: "Sort players" });
    fireEvent.click(within(sortGroup).getByRole("button", { name: "Name" }));
    await waitFor(() => {
      expect(searchPlayers).toHaveBeenLastCalledWith(
        "",
        expect.objectContaining({ sort: "name", offset: 0 })
      );
    });
  });

  it("switches to each player's last 10 games once somebody is ranked on them", async () => {
    const player = (full_name: string, extra: object) => ({
      player_id: full_name,
      full_name,
      position: "F",
      team_abbreviation: "LAL",
      is_active: true,
      career_games_played: 22,
      career_ppg: 21.3,
      mvp_score: 23.6,
      mvp_rank: 4,
      ...extra,
    });
    searchPlayers.mockResolvedValue({
      data: [
        player("Hot Hand", {
          last_10_games: 10,
          last_10_end_date: "2026-11-11",
          last_10_mvp_game_score: 28.1,
          last_10_ppg: 31.2,
          last_10_rank: 1,
          trend_direction: "up",
        }),
        player("New Arrival", { last_10_games: 3, last_10_ppg: 9.5, last_10_rank: null }),
      ],
      meta: { total: 2, limit: 10, offset: 0 },
    });
    listTeams.mockResolvedValue({ data: [], meta: { total: 0, limit: 1, offset: 0 } });
    render(
      <Providers>
        <PlayersPage />
      </Providers>
    );
    const row = async (name: string) => (await screen.findByText(name)).closest("tr")!;
    expect(await row("Hot Hand")).toHaveTextContent("23.6");
    expect(screen.queryByRole("img", { name: "Trending up" })).not.toBeInTheDocument();

    const games = await screen.findByRole("group", { name: "Games" });
    fireEvent.click(within(games).getByRole("button", { name: "Last 10" }));
    await waitFor(() => {
      expect(searchPlayers).toHaveBeenLastCalledWith(
        "",
        expect.objectContaining({ sort: "last_10", limit: 10, offset: 0 })
      );
    });
    expect(await screen.findByRole("columnheader", { name: "Avg MVP" })).toBeInTheDocument();
    const hot = await row("Hot Hand");
    expect(hot).toHaveTextContent("28.1");
    expect(hot).toHaveTextContent("31.2");
    expect(hot).toHaveTextContent("Nov 11");
    expect(within(hot).getByRole("img", { name: "Trending up" })).toBeInTheDocument();
    // Too few games to rank: the numbers still show.
    expect(await row("New Arrival")).toHaveTextContent("—New ArrivalLALF—39.5");

    // Name order keeps the last-10 numbers.
    fireEvent.click(screen.getByRole("button", { name: "Name" }));
    await waitFor(() => {
      expect(searchPlayers).toHaveBeenLastCalledWith("", expect.objectContaining({ sort: "name" }));
    });
    expect(await screen.findByRole("columnheader", { name: "Avg MVP" })).toBeInTheDocument();
  });
});
