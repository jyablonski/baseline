import { describe, expect, it } from "vitest";

import {
  hasLastTenView,
  leagueRatingAverages,
  netLines,
  paddedDomain,
  ratingMoves,
  ratingRanks,
  teamRatingPoints,
} from "@/lib/team-ratings";
import type { TeamSummary } from "@/lib/types";

const TEAM_A = "00000000-0000-4000-8000-000000000201";
const TEAM_B = "00000000-0000-4000-8000-000000000202";
const TEAM_C = "00000000-0000-4000-8000-000000000203";

function team(partial: Partial<TeamSummary> & Pick<TeamSummary, "team_id">): TeamSummary {
  return {
    abbreviation: "BOS",
    team_name: "Boston Celtics",
    conference: "East",
    division: "Atlantic",
    ...partial,
  };
}

describe("team ratings", () => {
  it("keeps only teams with finite Regular Season ratings", () => {
    expect(
      teamRatingPoints([
        team({
          team_id: TEAM_A,
          offensive_rating: 116.4,
          defensive_rating: 109.2,
          net_rating: 7.2,
        }),
        team({
          team_id: TEAM_B,
          abbreviation: "NYK",
          offensive_rating: null,
          defensive_rating: 110,
        }),
        team({
          team_id: TEAM_C,
          abbreviation: "BKN",
          offensive_rating: Number.NaN,
          defensive_rating: 112,
        }),
      ])
    ).toEqual([
      {
        team_id: TEAM_A,
        abbreviation: "BOS",
        team_name: "Boston Celtics",
        offensive_rating: 116.4,
        defensive_rating: 109.2,
        net_rating: 7.2,
      },
    ]);
  });

  it("reads the last 10 games' ratings and record for that view", () => {
    const boston = team({
      team_id: TEAM_A,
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
    });
    expect(teamRatingPoints([boston, team({ team_id: TEAM_B })], "last_10")).toEqual([
      expect.objectContaining({
        team_id: TEAM_A,
        offensive_rating: 108.1,
        defensive_rating: 112.5,
        net_rating: -4.4,
        wins: 4,
        losses: 6,
      }),
    ]);
  });

  it("offers the last 10 only once a team has played more than that", () => {
    const played = (wins: number, losses: number) =>
      team({
        team_id: TEAM_A,
        wins,
        losses,
        last_10_offensive_rating: 108.1,
        last_10_defensive_rating: 112.5,
        last_10_net_rating: -4.4,
      });
    const offered = (teams: TeamSummary[]) =>
      hasLastTenView(teams, teamRatingPoints(teams, "last_10"));
    expect(offered([played(6, 4)])).toBe(false);
    expect(offered([played(6, 5)])).toBe(true);
    expect(offered([team({ team_id: TEAM_A, wins: 6, losses: 5 })])).toBe(false);
  });

  it("measures each team's move from its earlier games", () => {
    const moved = (last: [number, number, number], changed: boolean | null = true) => {
      const teams = [
        team({
          team_id: TEAM_A,
          last_10_offensive_rating: last[0],
          last_10_defensive_rating: last[1],
          last_10_net_rating: last[2],
          earlier_games: 14,
          earlier_offensive_rating: 110.1,
          earlier_defensive_rating: 112.2,
          earlier_net_rating: -2.1,
          ratings_changed: changed,
        }),
        // Too few earlier games to compare with.
        team({
          team_id: TEAM_B,
          last_10_offensive_rating: 110,
          last_10_defensive_rating: 110,
          last_10_net_rating: 0,
        }),
      ];
      const moves = ratingMoves(teams, teamRatingPoints(teams, "last_10"));
      expect([...moves.keys()]).toEqual([TEAM_A]);
      return moves.get(TEAM_A);
    };
    expect(moved([117.5, 108.1, 9.4])).toEqual({
      games: 14,
      from: { offensive_rating: 110.1, defensive_rating: 112.2 },
      offense: 7.4,
      defense: -4.1,
      net: 11.5,
      changed: true,
      tone: "better",
    });
    expect(moved([101.1, 111.2, -10.1])?.tone).toBe("worse");
    // Both ends rose together: a real move, but net went nowhere.
    expect(moved([118.1, 119.2, -1.1])).toMatchObject({ changed: true, net: 1, tone: "steady" });
    expect(moved([117.5, 108.1, 9.4], false)?.tone).toBe("steady");
  });

  it("averages plotted teams for the quadrant lines", () => {
    expect(
      leagueRatingAverages([
        {
          team_id: TEAM_A,
          abbreviation: "BOS",
          team_name: "Boston Celtics",
          offensive_rating: 110,
          defensive_rating: 100,
          net_rating: 10,
        },
        {
          team_id: TEAM_B,
          abbreviation: "NYK",
          team_name: "New York Knicks",
          offensive_rating: 120,
          defensive_rating: 110,
          net_rating: 10,
        },
      ])
    ).toEqual({ offensive_rating: 115, defensive_rating: 105 });
    expect(leagueRatingAverages([])).toBeNull();
  });

  it("pads the axis domain so logos are not clipped", () => {
    const [min, max] = paddedDomain([110, 118]);
    expect(min).toBeLessThan(110);
    expect(max).toBeGreaterThan(118);
  });
});

describe("rating ranks and net lines", () => {
  const point = (team_id: string, scored: number, allowed: number) => ({
    team_id,
    abbreviation: team_id,
    team_name: team_id,
    offensive_rating: scored,
    defensive_rating: allowed,
    net_rating: scored - allowed,
  });

  it("ranks most scored, fewest allowed, and biggest net first, sharing ties", () => {
    const ranks = ratingRanks([point("A", 120, 110), point("B", 110, 105), point("C", 110, 115)]);
    expect(ranks.get("A")).toEqual({ offense: 1, defense: 2, net: 1 });
    expect(ranks.get("B")).toEqual({ offense: 2, defense: 1, net: 2 });
    expect(ranks.get("C")).toEqual({ offense: 2, defense: 3, net: 3 });
  });

  it("draws net −10 and +10, clipped to the plot", () => {
    const lines = netLines([105, 125], [105, 125]);
    expect(lines.map((line) => line.net)).toEqual([-10, 10]);
    // Net +10 runs from (115, 105) to (125, 115): allowed = scored − 10.
    expect(lines.find((line) => line.net === 10)).toEqual({
      net: 10,
      from: { x: 115, y: 105 },
      to: { x: 125, y: 115 },
    });
    // A line that only touches a corner is left out.
    expect(netLines([105, 125], [105, 125], [20])).toEqual([]);
  });
});
