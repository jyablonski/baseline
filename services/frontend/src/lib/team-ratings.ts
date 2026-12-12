import type { GamesWindow } from "@/lib/games-window";
import { STEADY_RATING_POINTS } from "@/lib/team-page";
import type { TeamSummary } from "@/lib/types";

export type TeamRatingPoint = {
  team_id: string;
  abbreviation: string;
  team_name: string;
  offensive_rating: number;
  defensive_rating: number;
  /** As the mart rounds it, so it matches the standings' Net column. */
  net_rating: number;
  wins?: number | null;
  losses?: number | null;
};

/** League ranks, 1 the best: best offense, stingiest defense, biggest net. */
export type RatingRanks = { offense: number; defense: number; net: number };

export function teamRatingPoints(
  teams: TeamSummary[],
  window: GamesWindow = "season"
): TeamRatingPoint[] {
  const lastTen = window === "last_10";
  return teams.flatMap((team) => {
    const offense = lastTen ? team.last_10_offensive_rating : team.offensive_rating;
    const defense = lastTen ? team.last_10_defensive_rating : team.defensive_rating;
    const net = lastTen ? team.last_10_net_rating : team.net_rating;
    if (
      offense == null ||
      defense == null ||
      net == null ||
      ![offense, defense, net].every(Number.isFinite)
    ) {
      return [];
    }
    return [
      {
        team_id: team.team_id,
        abbreviation: team.abbreviation,
        team_name: team.team_name,
        offensive_rating: offense,
        defensive_rating: defense,
        net_rating: net,
        wins: lastTen ? team.last_10_wins : team.wins,
        losses: lastTen ? team.last_10_losses : team.losses,
      },
    ];
  });
}

/** Where a team was before its last 10, and how far it has moved since. */
export type RatingMove = {
  /** Games before the last 10, up to 20. */
  games: number;
  from: { offensive_rating: number; defensive_rating: number };
  offense: number;
  defense: number;
  net: number;
  /** Past the team's usual game-to-game swings, by the mart's test. */
  changed: boolean;
  /** Which way net went; steady when the move is within usual swings or net barely moved. */
  tone: "better" | "worse" | "steady";
};

const roundTenth = (value: number) => Math.round(value * 10) / 10;

/** Each team's last 10 against its earlier games, for teams with enough of them. */
export function ratingMoves(
  teams: TeamSummary[],
  lastTenPoints: TeamRatingPoint[]
): Map<string, RatingMove> {
  const byId = new Map(teams.map((team) => [team.team_id, team]));
  return new Map(
    lastTenPoints.flatMap((point) => {
      const team = byId.get(point.team_id);
      const games = team?.earlier_games;
      const offense = team?.earlier_offensive_rating;
      const defense = team?.earlier_defensive_rating;
      const earlierNet = team?.earlier_net_rating;
      if (games == null || offense == null || defense == null || earlierNet == null) return [];
      const net = roundTenth(point.net_rating - earlierNet);
      const changed = team?.ratings_changed === true;
      const steady = !changed || Math.abs(net) < STEADY_RATING_POINTS;
      const move: RatingMove = {
        games,
        from: { offensive_rating: offense, defensive_rating: defense },
        offense: roundTenth(point.offensive_rating - offense),
        defense: roundTenth(point.defensive_rating - defense),
        net,
        changed,
        tone: steady ? "steady" : net > 0 ? "better" : "worse",
      };
      return [[point.team_id, move] as const];
    })
  );
}

/** Until some team has played more than 10, the last 10 and the season are the same games. */
export function hasLastTenView(teams: TeamSummary[], lastTenPoints: TeamRatingPoint[]) {
  return (
    lastTenPoints.length > 0 && teams.some((team) => (team.wins ?? 0) + (team.losses ?? 0) > 10)
  );
}

export function leagueRatingAverages(points: TeamRatingPoint[]) {
  const n = points.length;
  if (n === 0) return null;
  return {
    offensive_rating: points.reduce((sum, point) => sum + point.offensive_rating, 0) / n,
    defensive_rating: points.reduce((sum, point) => sum + point.defensive_rating, 0) / n,
  };
}

export function paddedDomain(values: number[], pad = 2): [number, number] {
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = Math.max(max - min, 4);
  const extra = Math.max(pad, span * 0.12);
  return [min - extra, max + extra];
}

/** Competition ranking ("1, 2, 2, 4"), so teams level on a number share a rank. */
function rankBy(points: TeamRatingPoint[], value: (point: TeamRatingPoint) => number) {
  return new Map(
    points.map((point) => [
      point.team_id,
      1 + points.filter((other) => value(other) > value(point)).length,
    ])
  );
}

export function ratingRanks(points: TeamRatingPoint[]): Map<string, RatingRanks> {
  const offense = rankBy(points, (point) => point.offensive_rating);
  const defense = rankBy(points, (point) => -point.defensive_rating);
  const net = rankBy(points, (point) => point.net_rating);
  return new Map(
    points.map((point) => [
      point.team_id,
      {
        offense: offense.get(point.team_id) ?? 0,
        defense: defense.get(point.team_id) ?? 0,
        net: net.get(point.team_id) ?? 0,
      },
    ])
  );
}

/**
 * The dashed equal-net diagonals, defense = offense − net, clipped to the plot's
 * domains. A net that never crosses the plot is left out.
 */
export function netLines(
  xDomain: [number, number],
  yDomain: [number, number],
  nets: readonly number[] = NET_LINES
) {
  const [x0, x1] = xDomain;
  const [y0, y1] = yDomain;
  return nets.flatMap((net) => {
    const start = Math.max(x0, y0 + net);
    const end = Math.min(x1, y1 + net);
    if (end <= start) return [];
    return [{ net, from: { x: start, y: start - net }, to: { x: end, y: end - net } }];
  });
}

/** Ten either way marks a clearly good or bad team without crowding the plot. */
export const NET_LINES = [-10, 10] as const;
