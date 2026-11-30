import type { ReactNode } from "react";

import {
  formatOrdinal,
  formatProbability,
  formatRecord,
  formatStat,
  formatWeekdayDate,
} from "@/lib/format";
import { homeWon } from "@/lib/game-story";
import { normalizeHex } from "@/lib/team-colors";
import { formatGameTime } from "@/lib/timezones";
import type { GameDetail, PlayerDetail, TeamDetail } from "@/lib/types";

/**
 * The 1200×630 link-preview cards for the game, team and player pages, drawn
 * by `next/og` (Satori). Satori takes inline styles only, lays out with
 * flexbox, and needs `display: flex` on any element with more than one child,
 * so every text run below is a single string.
 */

/** The site's paper, ink and accent (globals.css `--ct-*`). */
export const OG_COLORS = {
  paper: "#f4f1ea",
  ink: "#1a1a1a",
  ink2: "#5c574f",
  rule: "#d8d3c6",
  accent: "#2d5a27",
};

function Frame({
  eyebrow,
  footer,
  accent = OG_COLORS.accent,
  children,
}: {
  eyebrow: string;
  footer?: string | null;
  accent?: string;
  children: ReactNode;
}) {
  return (
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        padding: "64px 72px",
        background: OG_COLORS.paper,
        color: OG_COLORS.ink,
        fontFamily: "IBM Plex Sans",
        borderTop: `16px solid ${accent}`,
      }}
    >
      <div style={{ display: "flex", fontSize: 30, color: OG_COLORS.ink2 }}>{eyebrow}</div>
      <div style={{ display: "flex", flexDirection: "column" }}>{children}</div>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "flex-end",
          borderTop: `2px solid ${OG_COLORS.rule}`,
          paddingTop: 24,
          fontSize: 28,
          color: OG_COLORS.ink2,
        }}
      >
        <div style={{ display: "flex", maxWidth: 860 }}>{footer ?? ""}</div>
        <div
          style={{
            display: "flex",
            fontSize: 34,
            fontWeight: 600,
            color: OG_COLORS.ink,
            borderBottom: `4px solid ${OG_COLORS.accent}`,
          }}
        >
          Baseline
        </div>
      </div>
    </div>
  );
}

function tipLine(game: GameDetail) {
  const date = formatWeekdayDate(game.game_date);
  if (!game.start_time_et) return date;
  const { time, zone } = formatGameTime(game.game_date, game.start_time_et, null);
  return `${date} · ${time} ${zone}`;
}

/** Away row over home row, as the game header orders them. */
export function GameCard({ game }: { game: GameDetail }) {
  const final = game.status === "Final" && game.home_score != null && game.away_score != null;
  const winner = final ? (homeWon(game) ? "home" : "away") : null;
  const sides = [
    {
      side: "away" as const,
      abbreviation: game.away_team_abbreviation ?? "Away",
      name: game.away_team_name ?? "",
      score: game.away_score,
      record: formatRecord(game.away_wins, game.away_losses),
    },
    {
      side: "home" as const,
      abbreviation: game.home_team_abbreviation ?? "Home",
      name: game.home_team_name ?? "",
      score: game.home_score,
      record: formatRecord(game.home_wins, game.home_losses),
    },
  ];
  const homeName = game.home_team_nickname ?? game.home_team_abbreviation ?? "Home";
  const preview = [
    game.home_win_probability != null
      ? `Model: ${homeName} ${formatProbability(game.home_win_probability)}`
      : null,
    game.national_tv,
  ].filter(Boolean);

  return (
    <Frame
      eyebrow={final ? `Final · ${formatWeekdayDate(game.game_date)}` : tipLine(game)}
      footer={final ? game.lead_highlight : preview.join(" · ") || null}
    >
      {sides.map((team) => {
        const dim = winner != null && winner !== team.side;
        return (
          <div
            key={team.side}
            style={{
              display: "flex",
              alignItems: "baseline",
              justifyContent: "space-between",
              color: dim ? OG_COLORS.ink2 : OG_COLORS.ink,
            }}
          >
            <div style={{ display: "flex", alignItems: "baseline" }}>
              <div style={{ display: "flex", fontSize: 112, fontWeight: 600, width: 260 }}>
                {team.abbreviation}
              </div>
              <div style={{ display: "flex", fontSize: 36, color: OG_COLORS.ink2 }}>
                {team.name}
              </div>
            </div>
            <div
              style={{
                display: "flex",
                fontSize: final ? 112 : 44,
                fontWeight: final ? 600 : 400,
                color: final ? undefined : OG_COLORS.ink2,
              }}
            >
              {final ? String(team.score) : team.record}
            </div>
          </div>
        );
      })}
    </Frame>
  );
}

/** The team's own colour on the top rule, when the API has one. */
export function TeamCard({ team }: { team: TeamDetail }) {
  const standing = team.standing;
  const wins = standing?.wins ?? team.wins;
  const losses = standing?.losses ?? team.losses;
  const facts = [
    standing?.conference_rank != null
      ? `${formatOrdinal(standing.conference_rank)} in the ${standing.conference}`
      : null,
    standing?.streak ? `Streak ${standing.streak}` : null,
    standing?.last_10 ? `Last 10 ${standing.last_10}` : null,
  ].filter(Boolean);

  return (
    <Frame
      eyebrow={[team.abbreviation, team.conference, team.arena_name].filter(Boolean).join(" · ")}
      footer={facts.join(" · ") || null}
      accent={normalizeHex(team.primary_color) ?? OG_COLORS.accent}
    >
      <div style={{ display: "flex", fontSize: 88, fontWeight: 600, lineHeight: 1.1 }}>
        {team.team_name}
      </div>
      <div style={{ display: "flex", fontSize: 128, fontWeight: 600, marginTop: 8 }}>
        {formatRecord(wins, losses)}
      </div>
    </Frame>
  );
}

/** Season averages; "career" fields hold the loaded season (decision 0001). */
export function PlayerCard({ player }: { player: PlayerDetail }) {
  const played = player.career_games_played;
  const stats = [
    { label: "PTS", value: player.career_ppg },
    { label: "REB", value: player.career_rpg },
    { label: "AST", value: player.career_apg },
  ];
  const facts = [
    played > 0
      ? `${played === 1 ? "1 game" : `${played} games`} this season`
      : "No games yet this season",
    player.mvp_rank != null ? `MVP score rank #${player.mvp_rank}` : null,
  ].filter(Boolean);

  return (
    <Frame
      eyebrow={[player.team_abbreviation, player.position].filter(Boolean).join(" · ")}
      footer={facts.join(" · ")}
    >
      <div style={{ display: "flex", fontSize: 88, fontWeight: 600, lineHeight: 1.1 }}>
        {player.full_name}
      </div>
      {played > 0 ? (
        <div style={{ display: "flex", marginTop: 24 }}>
          {stats.map((stat) => (
            <div
              key={stat.label}
              style={{ display: "flex", flexDirection: "column", marginRight: 96 }}
            >
              <div style={{ display: "flex", fontSize: 96, fontWeight: 600 }}>
                {formatStat(stat.value)}
              </div>
              <div style={{ display: "flex", fontSize: 30, color: OG_COLORS.ink2 }}>
                {stat.label}
              </div>
            </div>
          ))}
        </div>
      ) : null}
    </Frame>
  );
}

/** For a page whose item couldn't be loaded: the site, not a broken image. */
export function FallbackCard({ title }: { title: string }) {
  return (
    <Frame eyebrow="NBA box scores, game logs and splits">
      <div style={{ display: "flex", fontSize: 96, fontWeight: 600 }}>{title}</div>
    </Frame>
  );
}
