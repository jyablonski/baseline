import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const searchPlayers = vi.fn();
const listTeams = vi.fn();
const listPlayerValue = vi.fn();

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  };
});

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
    listPlayerValue: (...args: unknown[]) => listPlayerValue(...args),
  },
  queryErrorMessage: (error: unknown) => (error instanceof Error ? error.message : "error"),
}));

import PlayersPage from "@/app/players/page";
import { Providers } from "@/components/providers";
import type { PlayerDirectoryEntry, SearchPlayersParams } from "@/lib/types";

const LEBRON: PlayerDirectoryEntry = {
  player_id: "p-lebron",
  full_name: "LeBron James",
  position: "Small Forward",
  team_abbreviation: "LAL",
  is_active: true,
  career_games_played: 70,
  career_mpg: 34.8,
  career_ppg: 21.3,
  career_rpg: 6.2,
  career_apg: 7.2,
  career_ts_pct: 0.612,
  mvp_season: "2025-26",
  mvp_score: 23.6,
  mvp_rank: 4,
  trend_direction: "up",
  trend_rank: 1,
  mvp_game_score_last_10: 28.1,
  mvp_game_score_baseline: 22.6,
  injury_status: "Day To Day",
  injury_detail: "Ankle",
};

const TEAMS = [
  { team_id: "t-was", abbreviation: "WAS", team_name: "Washington Wizards" },
  { team_id: "t-lal", abbreviation: "LAL", team_name: "Los Angeles Lakers" },
  { team_id: "t-atl", abbreviation: "ATL", team_name: "Atlanta Hawks" },
];

function page<T>(data: T[], total = data.length) {
  return { data, meta: { total, limit: 10, offset: 0 } };
}

/**
 * The directory, the one-row probe that decides whether Trending is offered,
 * and the one-row season count behind the header.
 */
function mockDirectory({ trending }: { trending: number }) {
  searchPlayers.mockImplementation(async (_search: string, params: SearchPlayersParams) => {
    if (params.limit !== 1) return page([LEBRON]);
    if (params.sort === "trend") return page(trending ? [LEBRON] : [], trending);
    return page([LEBRON], 482);
  });
}

// The page itself, not the one-row trending probe or season count.
const directoryCalls = () =>
  searchPlayers.mock.calls.filter(([, params]) => params.limit !== 1) as [
    string,
    SearchPlayersParams,
  ][];

function renderPage() {
  return render(
    <Providers>
      <PlayersPage />
    </Providers>
  );
}

describe("players directory", () => {
  beforeEach(() => {
    searchPlayers.mockReset();
    listTeams.mockReset();
    listTeams.mockResolvedValue(page(TEAMS));
    listPlayerValue.mockReset();
    // The value plot has its own tests; an empty ladder renders nothing here.
    listPlayerValue.mockResolvedValue(page([]));
  });

  it("lists this season's players with their minutes, shooting, injury and trend", async () => {
    mockDirectory({ trending: 1 });
    renderPage();

    await waitFor(() => {
      expect(searchPlayers).toHaveBeenCalledWith("", {
        team_id: undefined,
        position: undefined,
        season: "2025-26",
        played: true,
        sort: "mvp",
        limit: 10,
        offset: 0,
      });
    });
    // Waiting on the season means the directory is fetched once, not once without it.
    expect(directoryCalls()).toHaveLength(1);
    // The season's count, whatever the table below is filtered to.
    expect(
      await screen.findByText("482 players this season.", { exact: false })
    ).toBeInTheDocument();

    expect(await screen.findByRole("columnheader", { name: "MIN" })).toBeInTheDocument();
    expect(screen.getByRole("columnheader", { name: "TS%" })).toBeInTheDocument();
    const row = screen.getByRole("row", { name: /LeBron James/ });
    expect(within(row).getByText("34.8")).toBeInTheDocument();
    expect(within(row).getByText("61.2%")).toBeInTheDocument();
    expect(within(row).getByText("7.2")).toBeInTheDocument();
    expect(within(row).getByTestId("injury-pill")).toHaveTextContent("Day To Day · Ankle");
    expect(
      within(row).getByRole("img", {
        name: "Trending up. Last 10: 28.1 MVP game score · was 22.6",
      })
    ).toHaveTextContent("▲");
    expect(within(row).getByText("23.6")).toBeInTheDocument();

    const teamSelect = screen.getByRole("combobox", { name: "Team" });
    await waitFor(() => {
      expect(
        within(teamSelect)
          .getAllByRole("option")
          .map((option) => option.textContent)
      ).toEqual(["Team All", "ATL", "LAL", "WAS"]);
    });
  });

  it("offers Trending once anyone is trending, and sorts by it", async () => {
    mockDirectory({ trending: 1 });
    renderPage();

    const sortGroup = await screen.findByRole("group", { name: "Sort players" });
    const trending = await within(sortGroup).findByRole("button", { name: "Trending" });
    fireEvent.click(trending);
    await waitFor(() => {
      expect(directoryCalls().at(-1)?.[1]).toMatchObject({ sort: "trend", played: true });
    });
    expect(trending).toHaveAttribute("aria-pressed", "true");

    fireEvent.click(within(sortGroup).getByRole("button", { name: "Name" }));
    await waitFor(() => {
      expect(directoryCalls().at(-1)?.[1]).toMatchObject({ sort: "name", offset: 0 });
    });
  });

  it("leaves Trending out of the sorts while nobody qualifies", async () => {
    mockDirectory({ trending: 0 });
    renderPage();

    const sortGroup = await screen.findByRole("group", { name: "Sort players" });
    await waitFor(() => expect(searchPlayers).toHaveBeenCalledTimes(3));
    expect(
      within(sortGroup)
        .getAllByRole("button")
        .map((button) => button.textContent)
    ).toEqual(["MVP rank", "Name"]);
  });

  it("sorts by a clicked column and filters by position", async () => {
    mockDirectory({ trending: 0 });
    renderPage();

    fireEvent.click(await screen.findByRole("button", { name: "PPG" }));
    await waitFor(() => {
      expect(directoryCalls().at(-1)?.[1]).toMatchObject({ sort: "ppg", offset: 0 });
    });
    expect(await screen.findByRole("columnheader", { name: /PPG/ })).toHaveAttribute(
      "aria-sort",
      "descending"
    );

    fireEvent.change(screen.getByRole("combobox", { name: "Position" }), {
      target: { value: "Center" },
    });
    await waitFor(() => {
      expect(directoryCalls().at(-1)?.[1]).toMatchObject({ position: "Center", sort: "ppg" });
    });
  });

  it("shares one team filter between the table and the plot", async () => {
    mockDirectory({ trending: 0 });
    listPlayerValue.mockResolvedValue(
      page([
        {
          player_id: "p-lebron",
          full_name: "LeBron James",
          team_abbreviation: "LAL",
          mvp_season: "2025-26",
          mvp_score: 23.6,
          mvp_rank: 4,
          games_played: 60,
          salary: 50_000_000,
          salary_season: "2025-26",
        },
        {
          player_id: "p-trae",
          full_name: "Trae Young",
          team_abbreviation: "ATL",
          mvp_season: "2025-26",
          mvp_score: 20.1,
          mvp_rank: 9,
          games_played: 60,
          salary: 45_000_000,
          salary_season: "2025-26",
        },
      ])
    );
    renderPage();

    const teamSelect = await screen.findByRole("combobox", { name: "Team" });
    await waitFor(() => expect(within(teamSelect).getAllByRole("option")).toHaveLength(4));
    fireEvent.change(teamSelect, { target: { value: "t-lal" } });
    await waitFor(() => {
      expect(directoryCalls().at(-1)?.[1]).toMatchObject({ team_id: "t-lal" });
    });

    fireEvent.click(await screen.findByRole("button", { name: /Show chart/ }));
    const highlight = screen.getByLabelText("Highlight a team");
    expect(highlight).toHaveDisplayValue("LAL");

    fireEvent.change(highlight, { target: { value: "ATL" } });
    await waitFor(() => {
      expect(directoryCalls().at(-1)?.[1]).toMatchObject({ team_id: "t-atl" });
    });
    expect(teamSelect).toHaveValue("t-atl");
    expect(screen.getByText("482 players this season.", { exact: false })).toBeInTheDocument();
  });
});
