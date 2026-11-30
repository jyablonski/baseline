import type { Metadata } from "next";

import {
  formatOrdinal,
  formatProbability,
  formatRecord,
  formatShortDate,
  formatStat,
} from "@/lib/format";
import { homeWon } from "@/lib/game-story";
import { playerHref, teamHref } from "@/lib/nav";
import { TEAM_TAB_LABEL, teamTabHref, type TeamTab } from "@/lib/team-page";
import { formatGameTime } from "@/lib/timezones";
import type { GameDetail, PlayerDetail, TeamDetail } from "@/lib/types";

/**
 * Titles and descriptions for the game, player and team pages: what a search
 * result or a link preview shows. The root layout's template adds
 * " — Baseline" to every title. Times are Eastern: these are rendered without
 * the visitor's session.
 */

function shortName(game: GameDetail, side: "home" | "away") {
  return side === "home"
    ? (game.home_team_nickname ?? game.home_team_abbreviation ?? "Home")
    : (game.away_team_nickname ?? game.away_team_abbreviation ?? "Away");
}

/** Both scores once the game is Final, else null. */
function finalScore(game: GameDetail) {
  const { status, home_score: home, away_score: away } = game;
  return status === "Final" && home != null && away != null ? { home, away } : null;
}

/**
 * Away team first, as the game header and the schedule show it:
 * "Lakers 109, Warriors 118 — Nov 28", or "Lakers at Warriors — Nov 28" before
 * the final. The description says who won.
 */
export function gameTitle(game: GameDetail) {
  const away = shortName(game, "away");
  const home = shortName(game, "home");
  const date = formatShortDate(game.game_date);
  const score = finalScore(game);
  if (score) return `${away} ${score.away}, ${home} ${score.home} — ${date}`;
  return `${away} at ${home} — ${date}`;
}

export function gameDescription(game: GameDetail) {
  const score = finalScore(game);
  if (score) {
    const winner = homeWon(game) ? "home" : "away";
    const loser = winner === "home" ? "away" : "home";
    const high = Math.max(score.home, score.away);
    const low = Math.min(score.home, score.away);
    const result = `${shortName(game, winner)} beat the ${shortName(game, loser)} ${high}–${low}.`;
    const highlight = game.lead_highlight ? ` ${game.lead_highlight.replace(/\.$/, "")}.` : "";
    return `${result}${highlight} Box score, game flow and play-by-play.`;
  }

  const parts: string[] = [];
  if (game.start_time_et) {
    const { time, zone } = formatGameTime(game.game_date, game.start_time_et, null);
    parts.push(
      game.national_tv
        ? `Tip at ${time} ${zone} on ${game.national_tv}.`
        : `Tip at ${time} ${zone}.`
    );
  }
  if (game.home_win_probability != null) {
    parts.push(
      `Model: ${shortName(game, "home")} ${formatProbability(game.home_win_probability)}.`
    );
  }
  parts.push("Odds, injuries and back-to-backs.");
  return parts.join(" ");
}

/** "GSW · 26.1 PTS, 4.5 REB, 6.0 AST in 18 games this season. Game log, trends and contract." */
export function playerDescription(player: PlayerDetail) {
  const tail = "Game log, trends and contract.";
  const team = player.team_abbreviation;
  const played = player.career_games_played;
  if (played === 0) return team ? `${team}. ${tail}` : tail;

  const games = played === 1 ? "1 game" : `${played} games`;
  const stats =
    `${formatStat(player.career_ppg)} PTS, ${formatStat(player.career_rpg)} REB, ` +
    `${formatStat(player.career_apg)} AST in ${games} this season.`;
  return `${team ? `${team} · ` : ""}${stats} ${tail}`;
}

/** "Golden State Warriors", or "Golden State Warriors — Roster" off the Overview tab. */
export function teamTitle(team: Pick<TeamDetail, "team_name">, tab: TeamTab = "overview") {
  return tab === "overview" ? team.team_name : `${team.team_name} — ${TEAM_TAB_LABEL[tab]}`;
}

/** "12–8, 4th in the West. Schedule, roster, ratings and cap sheet." */
export function teamDescription(team: TeamDetail) {
  const wins = team.standing?.wins ?? team.wins;
  const losses = team.standing?.losses ?? team.losses;
  const rank = team.standing?.conference_rank;
  const conference = team.standing?.conference ?? team.conference;
  const tail = "Schedule, roster, ratings and cap sheet.";
  if (wins == null || losses == null) return tail;
  const record = formatRecord(wins, losses);
  const standing =
    rank != null && conference ? `, ${formatOrdinal(rank)} in the ${conference}` : "";
  return `${record}${standing}. ${tail}`;
}

/**
 * A page's title and description, with the canonical address they belong to.
 * `openGraph` replaces the root layout's rather than merging with it, so it
 * repeats the site name. Its title has no " — Baseline": previews show the
 * site name on their own line.
 */
function itemMetadata(title: string, description: string, path: string): Metadata {
  return {
    title,
    description,
    alternates: { canonical: path },
    openGraph: { title, description, url: path, siteName: "Baseline", type: "website" },
    // The route's opengraph-image fills og:image; X reads it when there is no
    // twitter:image, and this asks for the wide card rather than a thumbnail.
    twitter: { card: "summary_large_image", title, description },
  };
}

export function gameMetadata(game: GameDetail): Metadata {
  return itemMetadata(gameTitle(game), gameDescription(game), `/games/${game.game_id}`);
}

/** The canonical address keeps the tab but not `?season=`: only one season is loaded. */
export function teamMetadata(team: TeamDetail, tab: TeamTab = "overview"): Metadata {
  const path = teamTabHref(teamHref(team.team_name), new URLSearchParams(), tab);
  return itemMetadata(teamTitle(team, tab), teamDescription(team), path);
}

export function playerMetadata(player: PlayerDetail): Metadata {
  return itemMetadata(player.full_name, playerDescription(player), playerHref(player.full_name));
}
