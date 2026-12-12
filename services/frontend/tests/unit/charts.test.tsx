import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts");
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: React.ReactNode }) => <div>{children}</div>,
  };
});

import { GameFlowChart, GameFlowTooltip } from "@/components/charts/game-flow-chart";
import { FALLBACK_AWAY, FALLBACK_HOME } from "@/lib/team-colors";
import { SeasonLineChart } from "@/components/charts/season-line-chart";
import { StatBarChart } from "@/components/charts/stat-bar-chart";
import {
  QUADRANT_LABELS,
  RatingsTooltip,
  TeamLogoMarker,
  TeamRatingsScatter,
} from "@/components/charts/team-ratings-scatter";
import { WinLossDonut } from "@/components/charts/win-loss-donut";
import type { TeamSummary } from "@/lib/types";

const TEAM_A = "00000000-0000-4000-8000-000000000201";
const TEAM_B = "00000000-0000-4000-8000-000000000202";
const TEAM_BOS = "7927412c-868d-4650-b329-bdc07b20358c";
const TEAM_PHX = "811b221e-1e3e-4c60-ae9e-837b1572d757";

describe("charts", () => {
  it("switches the ratings plot to each team's last 10 games", () => {
    render(
      <TeamRatingsScatter
        teams={[
          {
            team_id: TEAM_BOS,
            abbreviation: "BOS",
            team_name: "Boston Celtics",
            conference: "East",
            division: "Atlantic",
            wins: 14,
            losses: 8,
            offensive_rating: 116.4,
            defensive_rating: 109.2,
            net_rating: 7.2,
            last_10_wins: 4,
            last_10_losses: 6,
            last_10_offensive_rating: 108.1,
            last_10_defensive_rating: 112.5,
            last_10_net_rating: -4.4,
          },
        ]}
      />
    );
    const games = screen.getByRole("group", { name: "Games" });
    expect(within(games).getByRole("button", { name: "Season" })).toHaveAttribute(
      "aria-pressed",
      "true"
    );
    expect(screen.getByText("League avg 116.4")).toBeInTheDocument();
    const ticks = () =>
      [...document.querySelectorAll(".recharts-cartesian-axis-tick")].map((t) => t.textContent);
    const seasonTicks = ticks();

    fireEvent.click(within(games).getByRole("button", { name: "Last 10" }));
    expect(screen.getByText(/each team's last 10/)).toBeInTheDocument();
    expect(screen.getByText("League avg 108.1")).toBeInTheDocument();
    // The scale holds still, so only the teams move.
    expect(seasonTicks.length).toBeGreaterThan(0);
    expect(ticks()).toEqual(seasonTicks);
  });

  it("marks teams past their usual swings and draws only the highlighted one's line", () => {
    const team = (team_id: string, name: string, moved: Partial<TeamSummary>): TeamSummary => ({
      team_id,
      abbreviation: name.slice(0, 3).toUpperCase(),
      team_name: name,
      conference: "East",
      division: "Atlantic",
      wins: 14,
      losses: 10,
      offensive_rating: 112,
      defensive_rating: 110,
      net_rating: 2,
      last_10_offensive_rating: 118,
      last_10_defensive_rating: 106,
      last_10_net_rating: 12,
      earlier_games: 14,
      earlier_offensive_rating: 108,
      earlier_defensive_rating: 113,
      earlier_net_rating: -5,
      ratings_changed: true,
      ...moved,
    });
    const { container } = render(
      <TeamRatingsScatter
        teams={[
          team("up", "Riser", {}),
          team("flat", "Steady", { ratings_changed: false }),
          team("new", "Newcomer", { earlier_games: null, ratings_changed: null }),
        ]}
      />
    );
    const tones = (name: string) =>
      [...container.querySelectorAll(`[data-${name}]`)].map((el) =>
        el.getAttribute(`data-${name}`)
      );
    expect(tones("mark")).toEqual([]);
    fireEvent.click(screen.getByRole("button", { name: "Last 10" }));
    expect(tones("mark")).toEqual(["better"]);
    expect(screen.getByText("▲ better net")).toBeInTheDocument();
    expect(tones("tail")).toEqual([]);

    // Any team's line can be inspected, in gray when the move is within usual swings.
    const picker = screen.getByRole("combobox", { name: "Highlight" });
    fireEvent.change(picker, { target: { value: "flat" } });
    expect(tones("tail")).toEqual(["steady"]);
    expect(tones("mark")).toEqual(["better"]);
  });

  it("sets the last 10 against earlier games in the tooltip", () => {
    render(
      <RatingsTooltip
        active
        payload={[
          {
            payload: {
              team_id: TEAM_BOS,
              abbreviation: "BOS",
              team_name: "Boston Celtics",
              offensive_rating: 108.1,
              defensive_rating: 112.5,
              net_rating: -4.4,
              ranks: { offense: 21, defense: 12, net: 23 },
              move: {
                games: 14,
                from: { offensive_rating: 119.8, defensive_rating: 113.5 },
                offense: -11.7,
                defense: -1,
                net: -10.7,
                changed: true,
                tone: "worse",
              },
            },
          },
        ]}
      />
    );
    expect(screen.getByText("vs 14 earlier")).toBeInTheDocument();
    expect(screen.getByText("Offense").closest("tr")).toHaveTextContent("108.121st11.7 worse");
    // Fewer points allowed is the better defense.
    expect(screen.getByText("Defense").closest("tr")).toHaveTextContent("112.512th1.0 better");
    expect(screen.getByText("Net").closest("tr")).toHaveTextContent("Net−4.423rd10.7 worse");
    expect(screen.getByText(/Moved more than its usual/)).toBeInTheDocument();
  });

  it("shows empty states", () => {
    render(<SeasonLineChart data={[]} />);
    expect(screen.getByText("No season averages")).toBeInTheDocument();
    render(<StatBarChart data={[]} bars={[{ dataKey: "wins", fill: "red" }]} />);
    expect(screen.getByText("No chart data")).toBeInTheDocument();
    render(<WinLossDonut wins={0} losses={0} />);
    expect(screen.getByText("No record yet")).toBeInTheDocument();
    render(<GameFlowChart events={[]} />);
    expect(screen.getByText("No PBP data available.")).toBeInTheDocument();
    const { container: emptyRatings } = render(<TeamRatingsScatter teams={[]} />);
    expect(emptyRatings).toBeEmptyDOMElement();
  });

  it("renders with data", () => {
    const { container } = render(<SeasonLineChart data={[{ season: "2024-25", ppg: 27.1 }]} />);
    expect(container.querySelector(".recharts-wrapper, svg, div")).toBeTruthy();
    render(
      <StatBarChart
        data={[{ name: "Home", wins: 10, losses: 5 }]}
        bars={[
          { dataKey: "wins", fill: "green", name: "Wins" },
          { dataKey: "losses", fill: "red" },
        ]}
      />
    );
    render(<WinLossDonut wins={10} losses={5} />);
    expect(screen.getByText("10–5")).toBeInTheDocument();
    render(
      <GameFlowChart
        events={[
          {
            game_id: "0042500405",
            action_number: 1,
            period: 1,
            clock: "PT11M50.00S",
            elapsed_seconds: 10,
            score_home: 0,
            score_away: 3,
            score_differential: -3,
            scoring_side: "away",
            description: "J. Brunson 3PT Jump Shot (3 PTS)",
          },
          {
            game_id: "0042500405",
            action_number: 2,
            period: 1,
            clock: "PT11M40.00S",
            elapsed_seconds: 20,
            score_home: 1,
            score_away: 3,
            score_differential: -2,
            scoring_side: "home",
          },
          {
            game_id: "0042500405",
            action_number: 3,
            period: 1,
            clock: "PT11M30.00S",
            elapsed_seconds: 30,
            score_home: 1,
            score_away: 6,
            score_differential: -5,
            scoring_side: "away",
          },
          {
            game_id: "0042500405",
            action_number: 4,
            period: 1,
            clock: "PT11M20.00S",
            elapsed_seconds: 40,
            score_home: 2,
            score_away: 6,
            score_differential: -4,
            scoring_side: "home",
          },
          {
            game_id: "0042500405",
            action_number: 5,
            period: 1,
            clock: "PT11M00.00S",
            elapsed_seconds: 60,
            score_home: 2,
            score_away: 16,
            score_differential: -14,
            scoring_side: "away",
          },
        ]}
        flow={{
          game_id: "0042500405",
          season: "2025-26",
          game_date: "2026-06-13",
          home_team_id: TEAM_A,
          away_team_id: TEAM_B,
          home_team_abbreviation: "SAS",
          away_team_abbreviation: "NYK",
          home_primary_color: "#000000",
          home_alternate_color: "#C4CED4",
          away_primary_color: "#006BB6",
          away_alternate_color: "#F58426",
          has_play_by_play: true,
        }}
      />
    );
    expect(screen.getByText("NYK scores")).toBeInTheDocument();
    expect(screen.getByText("SAS scores")).toBeInTheDocument();
    render(
      <GameFlowTooltip
        active
        payload={[
          {
            payload: {
              elapsed_seconds: 174,
              score_differential: 10,
              score_home: 18,
              score_away: 8,
              period: 1,
              clock: "PT03M06.00S",
              clock_remaining_seconds: 186,
              scoring_side: "home",
              player_name: null,
              action_type: "2pt",
              sub_type: "Driving Layup",
              description: "J. Brunson 2pt Driving Layup",
              away_abbreviation: "NYK",
              home_abbreviation: "SAS",
            },
          },
        ]}
      />
    );
    expect(screen.getByText("Q1 · 3:06")).toBeInTheDocument();
    const flowScore = document.querySelector(".recharts-tooltip-item-value") as HTMLElement;
    expect(flowScore).toHaveTextContent("NYK 8 – SAS 18 (+10)");
    expect(within(flowScore).getByText("NYK")).toHaveStyle({ color: FALLBACK_AWAY });
    expect(within(flowScore).getByText("SAS")).toHaveStyle({ color: FALLBACK_HOME });
    expect(screen.getByText("J. Brunson 2pt Driving Layup")).toBeInTheDocument();
    expect(screen.queryByText(/1630167|player_id/)).not.toBeInTheDocument();
    const { container: ratings } = render(
      <TeamRatingsScatter
        teams={[
          {
            team_id: TEAM_BOS,
            abbreviation: "BOS",
            team_name: "Boston Celtics",
            conference: "East",
            division: "Atlantic",
            offensive_rating: 116.4,
            defensive_rating: 109.2,
            net_rating: 7.2,
          },
        ]}
      />
    );
    expect(screen.getByRole("heading", { name: "Offense vs defense" })).toBeInTheDocument();
    expect(ratings.querySelectorAll("path.recharts-symbols")).toHaveLength(0);
    expect(ratings.querySelector(".recharts-scatter title")).toBeNull();
    expect(screen.queryByText(/possession-adjusted ORtg/i)).not.toBeInTheDocument();
    expect(screen.queryByText(/defensive axis is inverted/i)).not.toBeInTheDocument();
    expect(screen.getByText(QUADRANT_LABELS.topLeft)).toBeInTheDocument();
    expect(screen.getByText(QUADRANT_LABELS.topRight)).toBeInTheDocument();
    expect(screen.getByText(QUADRANT_LABELS.bottomLeft)).toBeInTheDocument();
    expect(screen.getByText(QUADRANT_LABELS.bottomRight)).toBeInTheDocument();
    const { container: logo } = render(
      <svg>
        <TeamLogoMarker
          cx={40}
          cy={40}
          payload={{
            team_id: TEAM_PHX,
            abbreviation: "PHX",
            team_name: "Phoenix Suns",
            offensive_rating: 112.6,
            defensive_rating: 111.1,
            net_rating: 1.5,
          }}
        />
      </svg>
    );
    // Markers are the bare logo: no background circle, no clip.
    expect(logo.querySelectorAll("circle")).toHaveLength(0);
    const image = logo.querySelector("image");
    expect(image).toHaveAttribute(
      "href",
      "https://cdn.nba.com/logos/nba/1610612756/primary/L/logo.svg"
    );
    expect(image).toHaveAttribute("width", "40");
    expect(image).toHaveAttribute("height", "40");
    expect(image).toHaveAttribute("x", "20");
    expect(image).toHaveAttribute("y", "20");
    expect(image).not.toHaveAttribute("clip-path");
    expect(logo.querySelector("text")).toBeNull();
    expect(logo.querySelector("title")).toBeNull();
    // The highlighted team gets a ring; the rest step back.
    const highlighted = render(
      <svg>
        <TeamLogoMarker
          cx={40}
          cy={40}
          payload={{
            team_id: TEAM_PHX,
            abbreviation: "PHX",
            team_name: "Phoenix Suns",
            offensive_rating: 112.6,
            defensive_rating: 111.1,
            net_rating: 1.5,
            highlighted: true,
          }}
        />
        <TeamLogoMarker
          cx={80}
          cy={40}
          payload={{
            team_id: TEAM_BOS,
            abbreviation: "BOS",
            team_name: "Boston Celtics",
            offensive_rating: 116.4,
            defensive_rating: 109.2,
            net_rating: 7.2,
            dimmed: true,
          }}
        />
      </svg>
    );
    expect(highlighted.container.querySelectorAll("circle")).toHaveLength(1);
    expect(highlighted.container.querySelectorAll("g[opacity='0.35']")).toHaveLength(1);
    // Every plotted team is in the picker, by name.
    const picker = screen.getByRole("combobox", { name: "Highlight" });
    expect(within(picker).getByRole("option", { name: "Boston Celtics" })).toBeInTheDocument();
    fireEvent.change(picker, { target: { value: TEAM_BOS } });
    expect(picker).toHaveValue(TEAM_BOS);
    render(
      <RatingsTooltip
        active
        payload={[
          {
            payload: {
              team_id: TEAM_PHX,
              abbreviation: "PHX",
              team_name: "Phoenix Suns",
              offensive_rating: 112.6,
              defensive_rating: 116.1,
              net_rating: -3.5,
              wins: 34,
              losses: 48,
              ranks: { offense: 21, defense: 21, net: 23 },
            },
          },
        ]}
      />
    );
    expect(screen.getByText("Phoenix Suns")).toBeInTheDocument();
    expect(screen.getByText("34–48")).toBeInTheDocument();
    expect(screen.getByText("Offense").closest("tr")).toHaveTextContent("Offense112.621st");
    expect(screen.getByText("Defense").closest("tr")).toHaveTextContent("Defense116.121st");
    // A negative net reads in the loss colour, with a real minus.
    expect(screen.getByText("−3.5")).toHaveClass("text-destructive");
    expect(screen.getByText("Net").closest("tr")).toHaveTextContent("23rd");
    expect(screen.queryByText(/Phoenix Suns: 112.6 scored/)).not.toBeInTheDocument();
    render(<GameFlowTooltip active payload={[]} />);
    const runPlay = (score_away: number, score_home: number, description: string) => ({
      elapsed_seconds: 30 + score_away,
      score_differential: score_home - score_away,
      score_home,
      score_away,
      period: 1,
      clock: "PT11M00.00S",
      clock_remaining_seconds: null,
      scoring_side: "away",
      player_name: null,
      action_type: null,
      sub_type: null,
      description,
      away_abbreviation: "NYK",
      home_abbreviation: "SAS",
      in_run: true,
    });
    const first = runPlay(3, 0, "J. Brunson 3PT Jump Shot");
    const second = runPlay(6, 0, "O. Anunoby 3PT Jump Shot");
    render(
      <GameFlowTooltip
        active
        payload={[{ payload: { ...second } }]}
        run={{
          title: "NYK 6–0 run",
          detail: "Q1 12:00–11:00 · 6-pt swing",
          color: "#006BB6",
          rising: false,
          anchor: { ...first, score_away: 0, score_differential: 0, in_run: false },
          last: second,
          plays: [first, second],
        }}
      />
    );
    const runPlays = screen.getByTestId("run-plays");
    expect(runPlays).toHaveTextContent("NYK 6–0 run");
    expect(within(runPlays).getByText(/J\. Brunson 3PT Jump Shot/)).toHaveStyle({
      fontWeight: "400",
    });
    expect(within(runPlays).getByText(/O\. Anunoby 3PT Jump Shot/)).toHaveStyle({
      fontWeight: "600",
    });
    render(
      <GameFlowChart
        events={[
          {
            game_id: "0022400001",
            action_number: 1,
            period: 5,
            clock: "PT5M00.00S",
            elapsed_seconds: 0,
            score_home: 0,
            score_away: 0,
            score_differential: 0,
          },
        ]}
        flow={{
          game_id: "0022400001",
          season: "2024-25",
          game_date: "2024-10-22",
          home_team_id: TEAM_A,
          away_team_id: TEAM_B,
          has_play_by_play: true,
          game_elapsed_seconds: 3180,
        }}
      />
    );
  });
});
