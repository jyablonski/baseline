import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { FallbackCard, GameCard, OG_COLORS, PlayerCard, TeamCard } from "@/components/og/cards";
import type { GameDetail, PlayerDetail, TeamDetail } from "@/lib/types";

const FINAL = {
  game_id: "g1",
  game_date: "2026-11-21",
  start_time_et: "19:30:00",
  status: "Final",
  home_team_abbreviation: "PHI",
  away_team_abbreviation: "MIL",
  home_team_name: "Philadelphia 76ers",
  away_team_name: "Milwaukee Bucks",
  home_team_nickname: "76ers",
  home_score: 132,
  away_score: 129,
  home_wins: 9,
  home_losses: 6,
  away_wins: 8,
  away_losses: 8,
  lead_highlight: "Tyler Herro scores 50",
} as GameDetail;

const UPCOMING = {
  ...FINAL,
  status: "Scheduled",
  home_score: null,
  away_score: null,
  lead_highlight: null,
  national_tv: "ESPN",
  home_win_probability: 0.48,
} as GameDetail;

// jsdom normalises inline colours to rgb().
const INK_2 = "rgb(92, 87, 79)";

describe("game card", () => {
  it("shows a final's score with the loser dimmed and the highlight underneath", () => {
    render(<GameCard game={FINAL} />);
    expect(screen.getByText("Final · Sat, Nov 21")).toBeInTheDocument();
    expect(screen.getByText("132")).toBeInTheDocument();
    expect(screen.getByText("Tyler Herro scores 50")).toBeInTheDocument();
    expect(screen.getByText("MIL").parentElement?.parentElement).toHaveStyle({ color: INK_2 });
    expect(screen.getByText("PHI").parentElement?.parentElement).not.toHaveStyle({
      color: INK_2,
    });
  });

  it("previews tip time, records, the model and TV before the game", () => {
    render(<GameCard game={UPCOMING} />);
    expect(screen.getByText("Sat, Nov 21 · 7:30 PM ET")).toBeInTheDocument();
    expect(screen.getByText("9–6")).toBeInTheDocument();
    expect(screen.getByText("8–8")).toBeInTheDocument();
    expect(screen.getByText("Model: 76ers 48% · ESPN")).toBeInTheDocument();
  });

  it("falls back to the date and placeholder names when the schedule is thin", () => {
    render(
      <GameCard
        game={{
          ...UPCOMING,
          start_time_et: null,
          national_tv: null,
          home_win_probability: null,
          home_team_abbreviation: null,
          away_team_abbreviation: null,
          home_team_name: null,
          away_team_name: null,
          home_team_nickname: null,
        }}
      />
    );
    expect(screen.getByText("Sat, Nov 21")).toBeInTheDocument();
    expect(screen.getByText("Away")).toBeInTheDocument();
    expect(screen.getByText("Home")).toBeInTheDocument();
  });
});

const TEAM = {
  team_id: "t-gsw",
  abbreviation: "GSW",
  team_name: "Golden State Warriors",
  conference: "West",
  division: "Pacific",
  arena_name: "Chase Center",
  primary_color: "#1D428A",
  wins: 7,
  losses: 8,
  standing: {
    season: "2026-27",
    conference: "West",
    conference_rank: 11,
    wins: 8,
    losses: 8,
    games_back: 4,
    streak: "L5",
    last_10: "5-5",
  },
} as TeamDetail;

describe("team card", () => {
  it("leads with the record and puts the team's colour on the top rule", () => {
    const { container } = render(<TeamCard team={TEAM} />);
    expect(screen.getByText("GSW · West · Chase Center")).toBeInTheDocument();
    expect(screen.getByText("8–8")).toBeInTheDocument();
    expect(screen.getByText("11th in the West · Streak L5 · Last 10 5-5")).toBeInTheDocument();
    expect(container.firstElementChild).toHaveStyle({ borderTop: "16px solid #1D428A" });
  });

  it("uses the site accent and the team's own record without a standing", () => {
    const { container } = render(
      <TeamCard team={{ ...TEAM, standing: null, primary_color: "not a colour" }} />
    );
    expect(screen.getByText("7–8")).toBeInTheDocument();
    expect(container.firstElementChild).toHaveStyle({
      borderTop: `16px solid ${OG_COLORS.accent}`,
    });
  });
});

const PLAYER = {
  player_id: "p1",
  full_name: "Nikola Jokić",
  position: "Center",
  team_abbreviation: "DEN",
  career_games_played: 14,
  career_ppg: 24.2,
  career_rpg: 10.4,
  career_apg: 9.1,
  mvp_rank: 4,
} as PlayerDetail;

describe("player card", () => {
  it("shows the season averages, games and MVP score rank", () => {
    render(<PlayerCard player={PLAYER} />);
    expect(screen.getByText("DEN · Center")).toBeInTheDocument();
    expect(screen.getByText("24.2")).toBeInTheDocument();
    expect(screen.getByText("REB")).toBeInTheDocument();
    expect(screen.getByText("14 games this season · MVP score rank #4")).toBeInTheDocument();
  });

  it("leaves the averages out before a first game", () => {
    render(<PlayerCard player={{ ...PLAYER, career_games_played: 0, mvp_rank: null }} />);
    expect(screen.queryByText("PTS")).not.toBeInTheDocument();
    expect(screen.getByText("No games yet this season")).toBeInTheDocument();
  });

  it("says one game, not one games", () => {
    render(<PlayerCard player={{ ...PLAYER, career_games_played: 1 }} />);
    expect(screen.getByText(/^1 game this season/)).toBeInTheDocument();
  });
});

describe("fallback card", () => {
  it("names the section", () => {
    render(<FallbackCard title="Teams" />);
    expect(screen.getByText("Teams")).toBeInTheDocument();
    expect(screen.getByText("Baseline")).toBeInTheDocument();
  });
});
