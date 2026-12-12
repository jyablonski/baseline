"use client";

import { useCallback, useState } from "react";
import {
  CartesianGrid,
  ResponsiveContainer,
  Scatter,
  ScatterChart,
  Tooltip,
  useChartHeight,
  useChartWidth,
  usePlotArea,
  useXAxisScale,
  useYAxisScale,
  XAxis,
  YAxis,
} from "recharts";

import { formatOrdinal, formatRecord, formatStat } from "@/lib/format";
import { GAMES_WINDOWS, type GamesWindow } from "@/lib/games-window";
import { teamHref } from "@/lib/nav";
import {
  hasLastTenView,
  leagueRatingAverages,
  netLines,
  paddedDomain,
  ratingMoves,
  ratingRanks,
  teamRatingPoints,
  type RatingMove,
  type RatingRanks,
  type TeamRatingPoint,
} from "@/lib/team-ratings";
import { teamLogoUrl } from "@/lib/team-logo";
import { placeBesideLine } from "@/lib/tooltip-placement";
import type { TeamSummary } from "@/lib/types";
import { cn } from "@/lib/utils";

const INK = "#1A1A1A";
const INK_2 = "#5C574F";
const INK_3 = "#8C8577";
const RULE = "#D8D3C6";
const PAPER = "#FBFAF5";
const GOOD = "#2D5A27";

const MOVE_STROKE: Record<RatingMove["tone"], string> = {
  better: "stroke-primary",
  worse: "stroke-destructive",
  steady: "stroke-ink-3",
};

const MOVE_FILL: Record<RatingMove["tone"], string> = {
  better: "fill-primary",
  worse: "fill-destructive",
  steady: "fill-ink-3",
};

/** Beside a logo's top right: an arrow for which way net went, a dot when it barely did. */
const MOVE_MARK: Record<RatingMove["tone"], string> = {
  better: "M 0 -4.5 L 5 4 L -5 4 Z",
  worse: "M 0 4.5 L 5 -4 L -5 -4 Z",
  steady: "M -3.5 0 A 3.5 3.5 0 1 0 3.5 0 A 3.5 3.5 0 1 0 -3.5 0 Z",
};

const tickStyle = { fill: INK_2, fontSize: 12 };

export const QUADRANT_LABELS = {
  topLeft: "Defense carrying",
  topRight: "Good on both ends",
  bottomLeft: "Struggling on both ends",
  bottomRight: "Offense carrying",
} as const;

const MARKER_SIZE = 40;

/** A plotted team, with what the marker and the tooltip need beyond the two ratings. */
export type RatingDatum = TeamRatingPoint & {
  ranks?: RatingRanks;
  /** The last 10 against earlier games, set only in the last-10 view. */
  move?: RatingMove;
  highlighted?: boolean;
  /** Another team is highlighted, so this one steps back. */
  dimmed?: boolean;
};

export function TeamLogoMarker({
  cx,
  cy,
  payload,
}: {
  cx?: number;
  cy?: number;
  payload?: RatingDatum;
}) {
  if (cx == null || cy == null || payload == null) return null;
  const logoUrl = teamLogoUrl(payload.abbreviation);
  return (
    <g opacity={payload.dimmed ? 0.35 : 1}>
      <a href={teamHref(payload.team_name)}>
        {payload.highlighted ? (
          <circle
            cx={cx}
            cy={cy}
            r={MARKER_SIZE / 2 + 5}
            fill={PAPER}
            stroke={INK}
            strokeWidth={2}
          />
        ) : null}
        {logoUrl ? (
          <image
            href={logoUrl}
            x={cx - MARKER_SIZE / 2}
            y={cy - MARKER_SIZE / 2}
            width={MARKER_SIZE}
            height={MARKER_SIZE}
            preserveAspectRatio="xMidYMid meet"
          />
        ) : (
          <text x={cx} y={cy + 4} textAnchor="middle" fontSize={9} fontWeight={700} fill={INK_2}>
            {payload.abbreviation}
          </text>
        )}
        {payload.move?.changed ? (
          <path
            d={MOVE_MARK[payload.move.tone]}
            transform={`translate(${cx + MARKER_SIZE / 2} ${cy - MARKER_SIZE / 2 + 4})`}
            data-mark={payload.move.tone}
            className={MOVE_FILL[payload.move.tone]}
            stroke={PAPER}
            strokeWidth={3}
            paintOrder="stroke"
            aria-hidden="true"
          />
        ) : null}
      </a>
    </g>
  );
}

function formatNet(value: number) {
  const rounded = Math.round(value * 10) / 10;
  if (rounded === 0) return "0.0";
  return `${rounded > 0 ? "+" : "−"}${Math.abs(rounded).toFixed(1)}`;
}

/** "3.4 better": spelled out, because a lower defensive rating is the better one. */
function formatMove(value: number, lowerIsBetter = false) {
  if (value === 0) return "same";
  return `${Math.abs(value).toFixed(1)} ${value > 0 !== lowerIsBetter ? "better" : "worse"}`;
}

export function RatingsTooltip({
  active,
  payload,
}: {
  active?: boolean;
  payload?: ReadonlyArray<{ payload?: RatingDatum }>;
}) {
  if (!active || !payload?.length) return null;
  const point = payload[0]?.payload;
  if (!point) return null;
  const net = point.net_rating;
  const move = point.move;
  const record =
    point.wins != null && point.losses != null ? formatRecord(point.wins, point.losses) : null;
  const row = (
    label: string,
    value: string,
    rank: number | undefined,
    change: string | undefined,
    tone?: string
  ) => (
    <tr>
      <td className="py-0.5 pr-6 text-ink-2">{label}</td>
      <td className={cn("tabular py-0.5 text-right font-semibold", tone)}>{value}</td>
      <td className="tabular py-0.5 pl-4 text-right text-ink-2">
        {rank == null ? null : formatOrdinal(rank)}
      </td>
      {change == null ? null : (
        <td className="tabular py-0.5 pl-4 text-right whitespace-nowrap">{change}</td>
      )}
    </tr>
  );
  return (
    <div className="min-w-60 border border-ink bg-background px-4 py-3 text-sm shadow-sm">
      <p className="flex items-baseline justify-between gap-6">
        <span className="font-semibold">{point.team_name}</span>
        {record ? <span className="tabular text-ink-2">{record}</span> : null}
      </p>
      <table className="mt-2 w-full">
        {move ? (
          <thead>
            <tr className="text-ink-2">
              <td />
              <th scope="col" className="text-right font-normal">
                Last 10
              </th>
              <th scope="col" className="pl-4 text-right font-normal">
                Rank
              </th>
              <th scope="col" className="pl-4 text-right font-normal whitespace-nowrap">
                vs {move.games} earlier
              </th>
            </tr>
          </thead>
        ) : null}
        <tbody>
          {row(
            "Offense",
            formatStat(point.offensive_rating),
            point.ranks?.offense,
            move && formatMove(move.offense)
          )}
          {row(
            "Defense",
            formatStat(point.defensive_rating),
            point.ranks?.defense,
            move && formatMove(move.defense, true)
          )}
        </tbody>
        <tbody className="border-t border-rule">
          {row(
            "Net",
            formatNet(net),
            point.ranks?.net,
            move && formatMove(move.net),
            net > 0 ? "text-primary" : net < 0 ? "text-destructive" : undefined
          )}
        </tbody>
      </table>
      {move ? (
        <p className="mt-2 text-ink-2">
          {move.changed
            ? "Moved more than its usual game-to-game swings"
            : "Within its usual game-to-game swings"}
        </p>
      ) : null}
    </div>
  );
}

function renderTeamLogo(props: { cx?: number; cy?: number; payload?: RatingDatum }) {
  return <TeamLogoMarker cx={props.cx} cy={props.cy} payload={props.payload} />;
}

/** Quadrants, the league-average lines, and the dashed equal-net diagonals. */
function RatingGuides({
  avgScored,
  avgAllowed,
  xDomain,
  yDomain,
}: {
  avgScored: number;
  avgAllowed: number;
  xDomain: [number, number];
  yDomain: [number, number];
}) {
  const plot = usePlotArea();
  const xScale = useXAxisScale();
  const yScale = useYAxisScale();
  if (plot == null || xScale == null || yScale == null) return null;

  const midX = xScale(avgScored);
  const midY = yScale(avgAllowed);
  if (midX == null || midY == null) return null;

  const { x, y, width, height } = plot;
  const pad = 12;
  const label = { fontSize: 13, fill: INK_2 };

  return (
    <g pointerEvents="none" aria-hidden="true">
      <rect
        x={midX}
        y={y}
        width={Math.max(x + width - midX, 0)}
        height={Math.max(midY - y, 0)}
        fill="rgba(45, 90, 39, 0.07)"
      />
      {netLines(xDomain, yDomain).map((line) => {
        const x1 = xScale(line.from.x);
        const y1 = yScale(line.from.y);
        const x2 = xScale(line.to.x);
        const y2 = yScale(line.to.y);
        if (x1 == null || y1 == null || x2 == null || y2 == null) return null;
        // Three quarters along, clear of the corners where the quadrant names sit.
        const lx = x1 + (x2 - x1) * 0.75;
        const ly = y1 + (y2 - y1) * 0.75;
        const angle = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI;
        return (
          <g key={line.net}>
            <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#A8A194" strokeDasharray="5 4" />
            <text
              x={lx}
              y={ly}
              dy={-4}
              transform={`rotate(${angle} ${lx} ${ly})`}
              textAnchor="middle"
              fontSize={12}
              fill={line.net > 0 ? GOOD : INK_2}
              stroke={PAPER}
              strokeWidth={4}
              paintOrder="stroke"
            >
              {`Net ${line.net > 0 ? "+" : "−"}${Math.abs(line.net)}`}
            </text>
          </g>
        );
      })}
      <line x1={midX} y1={y} x2={midX} y2={y + height} stroke={INK_3} />
      <line x1={x} y1={midY} x2={x + width} y2={midY} stroke={INK_3} />
      <text x={x + width - 8} y={midY - 6} textAnchor="end" fontSize={12} fill={INK_2}>
        League avg {formatStat(avgAllowed)}
      </text>
      <text x={midX + 6} y={y + height - 8} textAnchor="start" fontSize={12} fill={INK_2}>
        League avg {formatStat(avgScored)}
      </text>
      <text x={x + pad} y={y + pad + 12} textAnchor="start" style={label}>
        {QUADRANT_LABELS.topLeft}
      </text>
      <text
        x={x + width - pad}
        y={y + pad + 12}
        textAnchor="end"
        style={{ ...label, fill: GOOD, fontWeight: 600 }}
      >
        {QUADRANT_LABELS.topRight}
      </text>
      <text x={x + pad} y={y + height - pad} textAnchor="start" style={label}>
        {QUADRANT_LABELS.bottomLeft}
      </text>
      <text x={x + width - pad} y={y + height - pad} textAnchor="end" style={label}>
        {QUADRANT_LABELS.bottomRight}
      </text>
    </g>
  );
}

/**
 * A line to the hovered and highlighted teams' logos from where they were in
 * their earlier games. Cut off at the plot's edge rather than widening the axes.
 */
function RatingTails({ data, hovered }: { data: RatingDatum[]; hovered: string | null }) {
  const plot = usePlotArea();
  const xScale = useXAxisScale();
  const yScale = useYAxisScale();
  if (plot == null || xScale == null || yScale == null) return null;
  return (
    <svg
      x={plot.x}
      y={plot.y}
      width={plot.width}
      height={plot.height}
      viewBox={`${plot.x} ${plot.y} ${plot.width} ${plot.height}`}
      overflow="hidden"
      pointerEvents="none"
      aria-hidden="true"
    >
      {data.map((point) => {
        const { move } = point;
        if (move == null || !(point.highlighted || point.team_id === hovered)) return null;
        const x1 = xScale(move.from.offensive_rating);
        const y1 = yScale(move.from.defensive_rating);
        const x2 = xScale(point.offensive_rating);
        const y2 = yScale(point.defensive_rating);
        if (x1 == null || y1 == null || x2 == null || y2 == null) return null;
        // Stops at the logo's edge, since logos are see-through in places.
        const length = Math.hypot(x2 - x1, y2 - y1);
        const visible = length - MARKER_SIZE / 2;
        if (visible <= 0) return null;
        return (
          <g key={point.team_id} data-tail={move.tone} className={MOVE_STROKE[move.tone]}>
            <line
              x1={x1}
              y1={y1}
              x2={x1 + ((x2 - x1) * visible) / length}
              y2={y1 + ((y2 - y1) * visible) / length}
              strokeWidth={2}
            />
            <circle cx={x1} cy={y1} r={3.5} fill={PAPER} strokeWidth={2} />
          </g>
        );
      })}
    </svg>
  );
}

/**
 * The chart's tooltip, set where it leaves the hovered team's line in view. A team
 * without a line keeps the default spot.
 */
function PlacedTooltip({ data, hovered }: { data: RatingDatum[]; hovered: string | null }) {
  const width = useChartWidth();
  const height = useChartHeight();
  const xScale = useXAxisScale();
  const yScale = useYAxisScale();
  const [size, setSize] = useState({ width: 345, height: 210 });
  const measure = useCallback((node: HTMLDivElement | null) => {
    if (node == null) return;
    const next = { width: node.offsetWidth, height: node.offsetHeight };
    if (next.width === 0) return;
    setSize((current) =>
      current.width === next.width && current.height === next.height ? current : next
    );
  }, []);

  const point = data.find((datum) => datum.team_id === hovered);
  let position: { x: number; y: number } | undefined;
  if (point?.move && width != null && height != null && xScale && yScale) {
    const x = xScale(point.offensive_rating);
    const y = yScale(point.defensive_rating);
    const fromX = xScale(point.move.from.offensive_rating);
    const fromY = yScale(point.move.from.defensive_rating);
    if (x != null && y != null && fromX != null && fromY != null) {
      position = placeBesideLine({
        marker: { x, y },
        lineStart: { x: fromX, y: fromY },
        tooltip: size,
        chart: { width, height },
        gap: MARKER_SIZE / 2 + 6,
      });
    }
  }
  return (
    <Tooltip
      content={({ active, payload }) => (
        // Keyed so each team's tooltip is measured when it opens.
        <div key={hovered} ref={measure}>
          <RatingsTooltip active={active} payload={payload} />
        </div>
      )}
      position={position}
      cursor={false}
      isAnimationActive={false}
      animationDuration={0}
    />
  );
}

/** What the marks on the logos mean, under the last-10 view. */
function MoveKey({ moves }: { moves: Map<string, RatingMove> }) {
  if (moves.size === 0) return null;
  const tones = new Set([...moves.values()].filter((move) => move.changed).map((m) => m.tone));
  if (tones.size === 0) return <>No team has moved more than its usual swings. </>;
  return (
    <>
      Moved past usual swings since earlier games:{" "}
      {[
        tones.has("better") ? (
          <span key="better" className="text-primary">
            ▲ better net
          </span>
        ) : null,
        tones.has("worse") ? (
          <span key="worse" className="text-destructive">
            ▼ worse net
          </span>
        ) : null,
        tones.has("steady") ? <span key="steady">● similar net</span> : null,
      ]
        .filter((item) => item != null)
        .flatMap((item, index) => (index === 0 ? [item] : [" ", item]))}
      .{" "}
    </>
  );
}

/** Whole numbers outside the padded range, so the axis ends on a tick. */
function roundedDomain(values: number[]): [number, number] {
  const [min, max] = paddedDomain(values);
  return [Math.floor(min), Math.ceil(max)];
}

export function TeamRatingsScatter({ teams }: { teams: TeamSummary[] }) {
  const [highlight, setHighlight] = useState("");
  const [selected, setSelected] = useState<GamesWindow>("season");
  const [hovered, setHovered] = useState<string | null>(null);
  const seasonPoints = teamRatingPoints(teams);
  const lastTenPoints = teamRatingPoints(teams, "last_10");
  const hasLastTen = hasLastTenView(teams, lastTenPoints);
  const view = hasLastTen ? selected : "season";
  const points = view === "season" ? seasonPoints : lastTenPoints;
  const averages = leagueRatingAverages(points);
  if (points.length === 0 || averages == null) return null;

  const ranks = ratingRanks(points);
  const moves = ratingMoves(teams, lastTenPoints);
  const data: RatingDatum[] = points.map((point) => ({
    ...point,
    ranks: ranks.get(point.team_id),
    move: view === "last_10" ? moves.get(point.team_id) : undefined,
    // The select hands back a string whatever type the id arrived as.
    highlighted: String(point.team_id) === highlight,
    dimmed: Boolean(highlight) && String(point.team_id) !== highlight,
  }));
  // Drawn last so the highlighted logo sits on top of any it overlaps.
  data.sort((left, right) => Number(left.highlighted) - Number(right.highlighted));
  const options = [...points].sort((left, right) => left.team_name.localeCompare(right.team_name));

  // One set of axes for both views, so a logo that moves on the switch is a team
  // that changed and not the scale.
  const plotted = hasLastTen ? [...seasonPoints, ...lastTenPoints] : seasonPoints;
  const xDomain = roundedDomain(plotted.map((point) => point.offensive_rating));
  const yDomain = roundedDomain(plotted.map((point) => point.defensive_rating));

  return (
    <section className="w-full" aria-labelledby="team-ratings-heading">
      <div className="flex flex-wrap items-end justify-between gap-3 border-b border-rule-strong pb-3">
        <div>
          <h2 id="team-ratings-heading" className="type-module">
            Offense vs defense
          </h2>
          <p className="mt-1 text-sm text-ink-2">
            Points scored and allowed per 100 possessions
            {view === "last_10" ? ", each team's last 10" : null}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-sm text-ink-3">
            Highlight
            <select
              className={cn("field", highlight && "field-query")}
              value={highlight}
              onChange={(event) => setHighlight(event.target.value)}
            >
              <option value="">No team</option>
              {options.map((point) => (
                <option key={point.team_id} value={point.team_id}>
                  {point.team_name}
                </option>
              ))}
            </select>
          </label>
          {hasLastTen ? (
            <div className="flex border border-input" role="group" aria-label="Games">
              {GAMES_WINDOWS.map((option) => (
                <button
                  key={option.value}
                  type="button"
                  aria-pressed={option.value === view}
                  onClick={() => setSelected(option.value)}
                  className={cn("seg-btn normal-case", option.value === view && "seg-btn-active")}
                >
                  {option.label}
                </button>
              ))}
            </div>
          ) : null}
        </div>
      </div>

      <p className="mt-3 text-sm font-semibold text-primary">Better ↑</p>
      <div className="mx-auto mt-1 h-[360px] w-full sm:h-[520px]">
        <ResponsiveContainer width="100%" height="100%">
          <ScatterChart width={640} height={480} margin={{ top: 8, right: 8, bottom: 4, left: 0 }}>
            <CartesianGrid stroke={RULE} strokeOpacity={0.6} />
            <XAxis
              type="number"
              dataKey="offensive_rating"
              name="Offense"
              domain={xDomain}
              tick={tickStyle}
              tickFormatter={(value: number) => String(Math.round(value))}
              tickLine={false}
              axisLine={{ stroke: RULE }}
              tickCount={6}
            />
            <YAxis
              type="number"
              dataKey="defensive_rating"
              name="Defense"
              domain={yDomain}
              reversed
              tick={tickStyle}
              tickFormatter={(value: number) => String(Math.round(value))}
              tickLine={false}
              axisLine={{ stroke: RULE }}
              tickCount={6}
              width={44}
            />
            <RatingGuides
              avgScored={averages.offensive_rating}
              avgAllowed={averages.defensive_rating}
              xDomain={xDomain}
              yDomain={yDomain}
            />
            {view === "last_10" ? <RatingTails data={data} hovered={hovered} /> : null}
            <PlacedTooltip data={data} hovered={hovered} />
            <Scatter
              data={data}
              shape={renderTeamLogo}
              activeShape={renderTeamLogo}
              fill="none"
              stroke="none"
              legendType="none"
              isAnimationActive={false}
              onMouseEnter={(point: { payload?: RatingDatum }) =>
                setHovered(point.payload?.team_id ?? null)
              }
              onMouseLeave={() => setHovered(null)}
            />
          </ScatterChart>
        </ResponsiveContainer>
      </div>
      <p className="text-right text-sm font-semibold text-primary">Better →</p>
      <p className="mt-2 text-right text-sm text-ink-2">
        {view === "last_10" ? <MoveKey moves={moves} /> : null}
        Dashed lines: net rating. Hover or tap a team.
      </p>
    </section>
  );
}
