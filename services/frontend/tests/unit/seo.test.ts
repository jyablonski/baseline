import { describe, expect, it } from "vitest";

import {
  gameDescription,
  gameMetadata,
  playerMetadata,
  teamMetadata,
  gameTitle,
  playerDescription,
  teamDescription,
  teamTitle,
} from "@/lib/seo";
import type { GameDetail, PlayerDetail, TeamDetail } from "@/lib/types";

const FINAL = {
  game_id: "g1",
  season: "2026-27",
  season_type: "Regular Season",
  game_date: "2026-11-28",
  start_time_et: "19:30:00",
  status: "Final",
  home_team_id: "t-gsw",
  away_team_id: "t-lal",
  home_team_abbreviation: "GSW",
  away_team_abbreviation: "LAL",
  home_team_nickname: "Warriors",
  away_team_nickname: "Lakers",
  home_score: 118,
  away_score: 109,
  lead_highlight: "Stephen Curry: 32 pts, 4 reb, 8 ast",
} as GameDetail;

const UPCOMING = {
  ...FINAL,
  status: "Scheduled",
  home_score: null,
  away_score: null,
  lead_highlight: null,
  national_tv: "ESPN",
  home_win_probability: 0.62,
} as GameDetail;

describe("game metadata", () => {
  it("puts the away team first, with scores once final", () => {
    expect(gameTitle(FINAL)).toBe("Lakers 109, Warriors 118 — Nov 28");
    expect(gameTitle({ ...FINAL, home_score: 101 })).toBe("Lakers 109, Warriors 101 — Nov 28");
    expect(gameTitle(UPCOMING)).toBe("Lakers at Warriors — Nov 28");
  });

  it("falls back to abbreviations without nicknames", () => {
    const game = { ...UPCOMING, home_team_nickname: null, away_team_nickname: null };
    expect(gameTitle(game)).toBe("LAL at GSW — Nov 28");
    const unnamed = {
      ...game,
      home_team_abbreviation: null,
      away_team_abbreviation: null,
    };
    expect(gameTitle(unnamed)).toBe("Away at Home — Nov 28");
  });

  it("treats a Final without scores as not yet played", () => {
    expect(gameTitle({ ...FINAL, home_score: null })).toBe("Lakers at Warriors — Nov 28");
  });

  it("says who won and leads with the highlight", () => {
    expect(gameDescription(FINAL)).toBe(
      "Warriors beat the Lakers 118–109. Stephen Curry: 32 pts, 4 reb, 8 ast. Box score, game flow and play-by-play."
    );
    expect(
      gameDescription({ ...FINAL, home_score: 100, lead_highlight: "LeBron James: 40 pts." })
    ).toBe(
      "Lakers beat the Warriors 109–100. LeBron James: 40 pts. Box score, game flow and play-by-play."
    );
    expect(gameDescription({ ...FINAL, lead_highlight: null })).toBe(
      "Warriors beat the Lakers 118–109. Box score, game flow and play-by-play."
    );
  });

  it("previews tip time in Eastern, TV and the model before the game", () => {
    expect(gameDescription(UPCOMING)).toBe(
      "Tip at 7:30 PM ET on ESPN. Model: Warriors 62%. Odds, injuries and back-to-backs."
    );
    expect(gameDescription({ ...UPCOMING, national_tv: null, home_win_probability: null })).toBe(
      "Tip at 7:30 PM ET. Odds, injuries and back-to-backs."
    );
    expect(gameDescription({ ...UPCOMING, start_time_et: null })).toBe(
      "Model: Warriors 62%. Odds, injuries and back-to-backs."
    );
  });
});

describe("game page metadata", () => {
  it("carries the title, description and canonical address into Open Graph", () => {
    const title = "Lakers 109, Warriors 118 — Nov 28";
    const description = gameDescription(FINAL);
    expect(gameMetadata(FINAL)).toEqual({
      title,
      description,
      alternates: { canonical: "/games/g1" },
      openGraph: { title, description, url: "/games/g1", siteName: "Baseline", type: "website" },
      twitter: { card: "summary_large_image", title, description },
    });
  });
});

const PLAYER = {
  player_id: "p1",
  full_name: "Stephen Curry",
  team_abbreviation: "GSW",
  career_games_played: 18,
  career_ppg: 26.14,
  career_rpg: 4.5,
  career_apg: 6,
} as PlayerDetail;

describe("player metadata", () => {
  it("leads with team and this season's averages", () => {
    expect(playerDescription(PLAYER)).toBe(
      "GSW · 26.1 PTS, 4.5 REB, 6.0 AST in 18 games this season. Game log, trends and contract."
    );
    expect(playerDescription({ ...PLAYER, career_games_played: 1 })).toContain("in 1 game this");
    expect(playerDescription({ ...PLAYER, team_abbreviation: null })).toBe(
      "26.1 PTS, 4.5 REB, 6.0 AST in 18 games this season. Game log, trends and contract."
    );
  });

  it("drops the averages for a player with no games, and the team for a free agent", () => {
    expect(playerDescription({ ...PLAYER, career_games_played: 0 })).toBe(
      "GSW. Game log, trends and contract."
    );
    expect(playerDescription({ ...PLAYER, career_games_played: 0, team_abbreviation: null })).toBe(
      "Game log, trends and contract."
    );
  });
});

const TEAM = {
  team_id: "t-gsw",
  abbreviation: "GSW",
  team_name: "Golden State Warriors",
  conference: "West",
  division: "Pacific",
  wins: 11,
  losses: 9,
  standing: {
    season: "2026-27",
    conference: "West",
    conference_rank: 4,
    wins: 12,
    losses: 8,
    games_back: 3,
  },
} as TeamDetail;

describe("team metadata", () => {
  it("names the tab off the Overview", () => {
    expect(teamTitle(TEAM)).toBe("Golden State Warriors");
    expect(teamTitle(TEAM, "overview")).toBe("Golden State Warriors");
    expect(teamTitle(TEAM, "roster")).toBe("Golden State Warriors — Roster");
  });

  it("gives the standing's record and conference rank", () => {
    expect(teamDescription(TEAM)).toBe(
      "12–8, 4th in the West. Schedule, roster, ratings and cap sheet."
    );
  });

  it("falls back to the team's own record, and to no record at all", () => {
    expect(teamDescription({ ...TEAM, standing: null })).toBe(
      "11–9. Schedule, roster, ratings and cap sheet."
    );
    expect(teamDescription({ ...TEAM, standing: null, wins: undefined })).toBe(
      "Schedule, roster, ratings and cap sheet."
    );
  });
});

describe("team and player page metadata", () => {
  it("keeps the tab in a team's canonical address and drops everything else", () => {
    expect(teamMetadata(TEAM).alternates).toEqual({ canonical: "/teams/golden-state-warriors" });
    const roster = teamMetadata(TEAM, "roster");
    expect(roster.title).toBe("Golden State Warriors — Roster");
    expect(roster.alternates).toEqual({ canonical: "/teams/golden-state-warriors?tab=roster" });
    expect(roster.openGraph).toMatchObject({
      url: "/teams/golden-state-warriors?tab=roster",
      description: teamDescription(TEAM),
    });
  });

  it("names a player and points at their page", () => {
    expect(playerMetadata(PLAYER)).toMatchObject({
      title: "Stephen Curry",
      description: playerDescription(PLAYER),
      alternates: { canonical: "/players/stephen-curry" },
    });
  });
});
