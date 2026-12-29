import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { trendFixture } from "./player-trend-fixture";

const getPlayerGameLog = vi.fn();
const getPlayerTrend = vi.fn();
const listTransactions = vi.fn();

// Hoisted with the mocks below, which read them.
const { push, replace, findPlayerBySlug, overrides, PLAYER_FIXTURE, B2B_FIXTURE } = vi.hoisted(
  () => ({
    PLAYER_FIXTURE: {
      player_id: "player-1",
      full_name: "Stephen Curry",
      first_name: "Stephen",
      last_name: "Curry",
      team_abbreviation: "GSW",
      jersey_number: "30",
      position: "PG",
      height: "6-2",
      weight: 185,
      birth_date: "1988-03-14",
      is_active: true,
      career_games_played: 1000,
      seasons_played: 16,
      career_ppg: 24.6,
      career_rpg: 4.7,
      career_apg: 6.4,
      mvp_season: "2025-26",
      mvp_score: 22.8,
      mvp_rank: 7,
      injury_status: "Day To Day",
      injury_detail: "Ankle",
      injury_description: "Day To Day (Ankle) - Sprained his left ankle on Monday.",
    },
    B2B_FIXTURE: {
      player_id: "player-1",
      player_name: "Stephen Curry",
      total_back_to_backs: 2,
      games_played_in_b2b: 2,
      avg_pts_b2b: 28.6,
      avg_pts_non_b2b: 26.3,
    },
    push: vi.fn(),
    replace: vi.fn(),
    findPlayerBySlug: vi.fn(),
    // Per-test changes to the player and back-to-back fixtures; reset before each.
    overrides: {
      player: {} as Record<string, unknown>,
      b2b: {} as Record<string, unknown> | null,
    },
  })
);

const CURRY = {
  player_id: "player-1",
  full_name: "Stephen Curry",
  position: "PG",
  team_abbreviation: "GSW",
  is_active: true,
};

vi.mock("next/navigation", () => ({
  usePathname: () => "/players/stephen-curry",
  useRouter: () => ({ push, replace }),
  useSearchParams: () => new URLSearchParams("season=2025-26"),
}));

vi.mock("@/lib/api", () => ({
  api: {
    listTransactions: (...args: unknown[]) => listTransactions(...args),
    findPlayerBySlug: (...args: unknown[]) => findPlayerBySlug(...args),
    listSeasons: async () => ({
      data: [{ season: "2025-26" }],
      meta: { total: 1, limit: 1, offset: 0 },
    }),
    getPlayer: async () => ({
      ...PLAYER_FIXTURE,
      ...overrides.player,
    }),
    getPlayerBackToBacks: async () =>
      overrides.b2b === null ? null : { ...B2B_FIXTURE, ...overrides.b2b },
    getPlayerGameLog: (...args: unknown[]) => getPlayerGameLog(...args),
    getPlayerTrend: (...args: unknown[]) => getPlayerTrend(...args),
  },
  queryErrorMessage: (error: unknown) => (error instanceof Error ? error.message : "error"),
}));

import { PlayerView } from "@/components/players/player-view";
import { Providers } from "@/components/providers";

beforeEach(() => {
  getPlayerTrend.mockReset();
  getPlayerTrend.mockResolvedValue(null);
  overrides.player = {};
  overrides.b2b = {};
  findPlayerBySlug.mockReset();
  findPlayerBySlug.mockResolvedValue(CURRY);
  push.mockReset();
  replace.mockReset();
  listTransactions.mockResolvedValue({ data: [], meta: { total: 0, limit: 10, offset: 0 } });
});

const LOG_ROW = {
  game_id: "game-1",
  game_date: "2026-04-17",
  season: "2025-26",
  opponent_abbreviation: "PHX",
  location: "away",
  result: "L",
  minutes: 36,
  points: 17,
  rebounds: 4,
  assists: 4,
  steals: 2,
  blocks: 0,
  turnovers: 4,
  plus_minus: -13,
  season_type: "Regular Season",
  mvp_game_score: 12.4,
  is_back_to_back: false,
};

function renderPlayer(slug = "stephen-curry") {
  render(
    <Providers>
      <PlayerView slug={slug} />
    </Providers>
  );
}

/** The params of the latest game-log request. */
function lastLogParams() {
  return getPlayerGameLog.mock.calls.at(-1)?.[1] as Record<string, unknown>;
}

describe("player game log", () => {
  it("sorts on a header, flips on a second click, and resets the page", async () => {
    getPlayerGameLog.mockResolvedValue({
      data: [LOG_ROW],
      meta: { total: 60, limit: 25, offset: 0 },
    });
    renderPlayer();
    await screen.findByText(/1–25 of 60\./);

    fireEvent.click(screen.getByRole("button", { name: "Next →" }));
    await waitFor(() => expect(lastLogParams()).toMatchObject({ offset: 25 }));
    expect(await screen.findByText(/26–50 of 60\./)).toBeInTheDocument();

    for (const [label, key] of [
      ["Min", "minutes"],
      ["Pts", "points"],
      ["Reb", "rebounds"],
      ["Ast", "assists"],
      ["Stl", "steals"],
      ["Blk", "blocks"],
      ["Tov", "turnovers"],
      ["+/-", "plus_minus"],
      ["MVP", "mvp_game_score"],
    ]) {
      fireEvent.click(await screen.findByRole("button", { name: label }));
      await waitFor(() =>
        expect(lastLogParams()).toMatchObject({ sort: key, order: "desc", offset: 0 })
      );
    }
    // Back to Date, newest first: the first page the cache already holds.
    // The active column's name carries its arrow ("Date ↓").
    fireEvent.click(await screen.findByRole("button", { name: /^Date/ }));
    expect(await screen.findByRole("button", { name: "Date ↓" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Date ↓" }));
    await waitFor(() =>
      expect(lastLogParams()).toMatchObject({ sort: "game_date", order: "asc", offset: 0 })
    );
  });

  it("pages back and forth and filters to back-to-backs from the first page", async () => {
    getPlayerGameLog.mockResolvedValue({
      data: [LOG_ROW],
      meta: { total: 30, limit: 25, offset: 0 },
    });
    renderPlayer();
    const prev = await screen.findByRole("button", { name: "← Prev" });
    expect(prev).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "Next →" }));
    await waitFor(() => expect(lastLogParams()).toMatchObject({ offset: 25 }));
    expect(await screen.findByRole("button", { name: "Next →" })).toBeDisabled();
    // Back to a page the cache holds, so no new request: the range says where we are.
    fireEvent.click(screen.getByRole("button", { name: "← Prev" }));
    expect(await screen.findByText(/1–25 of 30\./)).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Next →" }));
    fireEvent.click(screen.getByRole("checkbox"));
    await waitFor(() =>
      expect(lastLogParams()).toMatchObject({ is_back_to_back: true, offset: 0 })
    );
  });

  it("says so when the filter has no games, and when the log fails", async () => {
    getPlayerGameLog.mockResolvedValueOnce({ data: [], meta: { total: 0, limit: 25, offset: 0 } });
    renderPlayer();
    expect(await screen.findByText("No game log for this filter yet.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Next →" })).not.toBeInTheDocument();

    getPlayerGameLog.mockRejectedValue(new Error("Game log unavailable"));
    fireEvent.click(screen.getByRole("checkbox"));
    // The app's query client retries once before showing an error.
    expect(
      await screen.findByText("Game log unavailable", undefined, { timeout: 3000 })
    ).toBeInTheDocument();
  });
});

describe("player page lookup", () => {
  it("says so when no player has the slug, or the lookup fails", async () => {
    findPlayerBySlug.mockResolvedValueOnce(null);
    renderPlayer("nobody");
    expect(await screen.findByText("Player not found.")).toBeInTheDocument();
  });

  it("surfaces a failed lookup", async () => {
    findPlayerBySlug.mockRejectedValue(new Error("This player name matches multiple players."));
    renderPlayer("jalen-williams");
    expect(
      await screen.findByText("This player name matches multiple players.", undefined, {
        timeout: 3000,
      })
    ).toBeInTheDocument();
  });

  it("moves a loose slug to the canonical one and adds the player to compare", async () => {
    getPlayerGameLog.mockResolvedValue({
      data: [LOG_ROW],
      meta: { total: 1, limit: 25, offset: 0 },
    });
    renderPlayer("Stephen-Curry");
    await waitFor(() =>
      expect(replace).toHaveBeenCalledWith("/players/stephen-curry?season=2025-26")
    );
    fireEvent.click(await screen.findByRole("button", { name: "Add to compare" }));
    expect(push).toHaveBeenCalledWith("/players/compare?ids=player-1&season=2025-26");
  });
});

describe("player profile", () => {
  it("uses full identity metadata, recent points, and PBP log links", async () => {
    listTransactions.mockResolvedValue({ data: [], meta: { total: 0, limit: 10, offset: 0 } });
    getPlayerGameLog.mockResolvedValue({
      data: [
        {
          game_id: "game-1",
          game_date: "2026-04-17",
          season: "2025-26",
          opponent_abbreviation: "PHX",
          location: "away",
          result: "L",
          minutes: 36,
          points: 17,
          rebounds: 4,
          assists: 4,
          steals: 2,
          blocks: 0,
          turnovers: 4,
          plus_minus: -13,
          season_type: "Regular Season",
          mvp_game_score: 12.4,
          is_back_to_back: false,
        },
      ],
      meta: { total: 1, limit: 10, offset: 0 },
    });

    render(
      <Providers>
        <PlayerView slug="stephen-curry" />
      </Providers>
    );

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Stephen Curry" })).toBeInTheDocument();
    });
    const injury = screen.getByTestId("player-injury");
    expect(injury).toHaveTextContent("Day To Day · Ankle");
    expect(injury).toHaveTextContent("Sprained his left ankle on Monday.");
    const identity = screen.getByText("GSW").parentElement;
    expect(identity).toHaveTextContent("GSW");
    expect(identity).toHaveTextContent("#30");
    expect(identity).toHaveTextContent("PG");
    // Height is not shown: rosters have stored it as inches ("74.0") as well as "6-2".
    expect(identity).not.toHaveTextContent("6’2”");
    expect(identity).not.toHaveTextContent("6-2");
    expect(identity).toHaveTextContent("b. 14 Mar 1988");
    expect(identity).toHaveTextContent("Active");
    expect(screen.queryByText("Seasons")).not.toBeInTheDocument();
    expect(screen.queryByText("Points per game by season")).not.toBeInTheDocument();
    expect(screen.getByText("2025-26 MVP rank")).toBeInTheDocument();
    expect(screen.getByText("#7")).toBeInTheDocument();
    expect(await screen.findByRole("button", { name: "MVP" })).toBeInTheDocument();
    expect(screen.getByText("12.4")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "PBP" })).toHaveAttribute(
      "href",
      "/games/game-1?season=2025-26"
    );
    // No transactions on file: the section is left out entirely.
    expect(listTransactions).toHaveBeenCalledWith({ player_id: "player-1", limit: 10, offset: 0 });
    expect(screen.queryByRole("heading", { name: "Transactions" })).not.toBeInTheDocument();
    // Too few games for a trend: the API says null and the section is not drawn.
    expect(getPlayerTrend).toHaveBeenCalledWith("player-1");
    expect(screen.queryByTestId("player-trend")).not.toBeInTheDocument();
  });

  it("shows form against the earlier games once there are enough", async () => {
    listTransactions.mockResolvedValue({ data: [], meta: { total: 0, limit: 10, offset: 0 } });
    getPlayerGameLog.mockResolvedValue({ data: [], meta: { total: 0, limit: 10, offset: 0 } });
    getPlayerTrend.mockResolvedValue(trendFixture());
    render(
      <Providers>
        <PlayerView slug="stephen-curry" />
      </Providers>
    );
    const section = await screen.findByTestId("player-trend");
    expect(within(section).getByRole("heading", { name: "Form" })).toBeInTheDocument();
    expect(section).toHaveTextContent("▲ Trending up");
    expect(section).toHaveTextContent(
      "Last 10 games: 31.2 points a game, against 26.0 in the 20 games before."
    );

    // MVP game score, then the box stats that beat their usual swings.
    const tiles = within(section).getAllByTestId("trend-tile");
    expect(tiles.map((tile) => tile.querySelector("p")?.textContent)).toEqual([
      "MVP game score",
      "Points",
      "Turnovers",
      "Rebounds",
    ]);
    expect(tiles[0]).toHaveTextContent("28.1▲ +5.5prior 20: 22.6");
    // Fewer turnovers is good: green, and the arrow follows the number down.
    const turnovers = within(tiles[2]).getByText("▼ -1.0", { exact: false });
    expect(turnovers).toHaveAttribute("data-tone", "better");
    expect(tiles[3]).toHaveTextContent("4.6steady");
    expect(tiles[0].querySelector("[data-slot=sparkline]")).not.toBeNull();

    expect(section).toHaveTextContent("All stats5 of 12 changed");
    const rows = within(section).getAllByRole("row").slice(1);
    const cells = (label: string) =>
      within(rows.find((row) => row.textContent?.startsWith(label))!).getAllByRole("cell");
    expect(cells("TS%")[1]).toHaveTextContent("64.1%");
    // Moved, but within the usual swings.
    expect(cells("TS%")[3]).toHaveTextContent("steady");
    // Minutes beat the swings: the number shows, without a judgement.
    expect(within(cells("MIN")[3]).getByText("▲ +3.1")).toHaveAttribute("data-tone", "neutral");
  });

  it("shows the player's transactions once there are any", async () => {
    getPlayerGameLog.mockResolvedValue({ data: [], meta: { total: 0, limit: 10, offset: 0 } });
    listTransactions.mockResolvedValue({
      data: [
        {
          transaction_key: "tx-1",
          transaction_date: "2025-07-06",
          season: "2025-26",
          description: "The Golden State Warriors signed Stephen Curry to a contract extension.",
          team_count: 1,
          player_count: 1,
          source_url: "https://www.basketball-reference.com/leagues/NBA_2026_transactions.html",
          team_names: ["Golden State Warriors"],
          team_abbreviations: ["GSW"],
          player_names: ["Stephen Curry"],
          linked_player_names: ["Stephen Curry"],
        },
      ],
      meta: { total: 1, limit: 10, offset: 0 },
    });
    render(
      <Providers>
        <PlayerView slug="stephen-curry" />
      </Providers>
    );
    expect(await screen.findByRole("heading", { name: "Transactions" })).toBeInTheDocument();
    expect(
      screen.getByText("The Golden State Warriors signed Stephen Curry to a contract extension.")
    ).toBeInTheDocument();
  });
});

describe("player page details", () => {
  it("leaves out what a sparse profile doesn't have", async () => {
    overrides.player = {
      jersey_number: null,
      weight: null,
      is_active: false,
      injury_status: null,
      mvp_season: null,
      mvp_rank: null,
    };
    overrides.b2b = null;
    getPlayerGameLog.mockResolvedValue({
      data: [LOG_ROW],
      meta: { total: 1, limit: 25, offset: 0 },
    });
    renderPlayer();
    const identity = (await screen.findByText("Inactive")).parentElement;
    expect(identity).not.toHaveTextContent("#30");
    expect(identity).not.toHaveTextContent("lb");
    expect(screen.queryByTestId("player-injury")).not.toBeInTheDocument();
    expect(screen.getByText("Season MVP rank")).toBeInTheDocument();
    expect(
      await screen.findByText("No back-to-back stats yet for this player.")
    ).toBeInTheDocument();
  });

  it("marks wins, back-to-backs and games without play-by-play in the log", async () => {
    overrides.player = { injury_description: null };
    getPlayerGameLog.mockResolvedValue({
      data: [
        { ...LOG_ROW, game_id: null, result: "W", location: "home", is_back_to_back: true },
        { ...LOG_ROW, game_id: "game-2", result: "", season: null },
      ],
      meta: { total: 2, limit: 25, offset: 0 },
    });
    renderPlayer();
    const rows = await screen.findAllByRole("row");
    const [win, blank] = rows.slice(1);
    expect(win).toHaveClass("bg-row-b2b");
    expect(within(win).getByText("W")).toHaveClass("text-primary");
    expect(within(win).getByText("B2B")).toBeInTheDocument();
    expect(within(win).queryByRole("link", { name: "PBP" })).not.toBeInTheDocument();
    expect(within(blank).getByRole("link", { name: "PBP" })).toHaveAttribute(
      "href",
      "/games/game-2"
    );
    expect(screen.getByTestId("player-injury")).not.toHaveTextContent("Sprained");
  });

  it("says why a game was missed, and DNP when he was not on the injury report", async () => {
    const missed = { ...LOG_ROW, minutes: null, points: null, mvp_game_score: null };
    getPlayerGameLog.mockResolvedValue({
      data: [
        { ...missed, game_id: "game-3", injury_status: "Out", injury_detail: "Calf" },
        { ...missed, game_id: "game-2", injury_status: "Out For Season", injury_detail: null },
        { ...missed, minutes: 0 },
      ],
      meta: { total: 3, limit: 25, offset: 0 },
    });
    renderPlayer();
    const [hurt, noDetail, benched] = (await screen.findAllByRole("row")).slice(1);
    expect(within(hurt).getByText("Out · Calf")).toHaveAttribute("colspan", "9");
    expect(within(noDetail).getByText("Out For Season")).toBeInTheDocument();
    expect(within(benched).getByText("DNP")).toBeInTheDocument();
  });

  it("reads a drop on the second night in red, and leaves it out without both averages", async () => {
    overrides.b2b = { avg_pts_b2b: 22.1, avg_pts_non_b2b: 26.3 };
    getPlayerGameLog.mockResolvedValue({
      data: [LOG_ROW],
      meta: { total: 1, limit: 25, offset: 0 },
    });
    const { unmount } = render(
      <Providers>
        <PlayerView slug="stephen-curry" />
      </Providers>
    );
    expect(await screen.findByText("-4.2 PTS on the second night.")).toHaveClass(
      "text-destructive"
    );
    unmount();

    overrides.b2b = { avg_pts_b2b: null };
    renderPlayer();
    expect(await screen.findByText("Back-to-backs")).toBeInTheDocument();
    expect(screen.queryByText(/PTS on the second night/)).not.toBeInTheDocument();
  });
});
