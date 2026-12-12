"use client";

import { Suspense, useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";

import { PlayerValuePlot } from "@/components/players/value-plot";
import { Checkbox } from "@/components/ui/checkbox";
import { EmptyState, ErrorState, LoadingState } from "@/components/query-state";
import { useDebounce } from "@/hooks/use-debounce";
import { useSeason } from "@/hooks/use-season";
import { api, queryErrorMessage } from "@/lib/api";
import { formatNumber, formatShortDate, formatStat } from "@/lib/format";
import { GAMES_WINDOWS, type GamesWindow } from "@/lib/games-window";
import { playerHref, withSeason } from "@/lib/nav";
import { TREND_DIRECTION_LABEL } from "@/lib/player-trends";
import type { PlayerSort, PlayerSummary } from "@/lib/types";
import { cn } from "@/lib/utils";

const PAGE_SIZE = 10;

const SORT_OPTIONS: { value: "mvp" | "name"; label: string }[] = [
  { value: "mvp", label: "MVP rank" },
  { value: "name", label: "Name" },
];

/** The table's numbers for one view, so both share a row. */
function viewStats(player: PlayerSummary, view: GamesWindow) {
  return view === "last_10"
    ? {
        rank: player.last_10_rank,
        mvp: player.last_10_mvp_game_score,
        games: player.last_10_games,
        ppg: player.last_10_ppg,
        rpg: player.last_10_rpg,
        apg: player.last_10_apg,
      }
    : {
        rank: player.mvp_rank,
        mvp: player.mvp_score,
        games: player.career_games_played,
        ppg: player.career_ppg,
        rpg: player.career_rpg,
        apg: player.career_apg,
      };
}

function TrendMark({ direction }: { direction: PlayerSummary["trend_direction"] }) {
  if (direction !== "up" && direction !== "down") return null;
  return (
    <span
      role="img"
      aria-label={TREND_DIRECTION_LABEL[direction]}
      title={TREND_DIRECTION_LABEL[direction]}
      className={cn("ml-1.5 text-xs", direction === "up" ? "text-primary" : "text-destructive")}
    >
      {direction === "up" ? "▲" : "▼"}
    </span>
  );
}

export default function PlayersPage() {
  return (
    <Suspense fallback={<LoadingState label="Loading players…" />}>
      <PlayersDirectory />
    </Suspense>
  );
}

function PlayersDirectory() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { season, isLoading: seasonLoading } = useSeason();
  const [search, setSearch] = useState(() => searchParams.get("search") ?? "");
  const [teamId, setTeamId] = useState("");
  const [sort, setSort] = useState<"mvp" | "name">("mvp");
  const [selectedView, setSelectedView] = useState<GamesWindow>("season");
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [page, setPage] = useState(0);
  const debounced = useDebounce(search, 300);

  const togglePlayer = useCallback((playerId: string) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(playerId)) next.delete(playerId);
      else next.add(playerId);
      return next;
    });
  }, []);

  useEffect(() => {
    const next = debounced.trim();
    const current = searchParams.get("search") ?? "";
    if (next === current) return;
    const params = new URLSearchParams(searchParams.toString());
    if (next) params.set("search", next);
    else params.delete("search");
    router.replace(params.toString() ? `/players?${params}` : "/players");
  }, [debounced, router, searchParams]);

  // One row answers whether anybody has a ranked last 10 yet; until then there is
  // no switch, since the two views would be the same games.
  const lastTenQuery = useQuery({
    queryKey: ["players", "has-last-10", season],
    queryFn: () =>
      api.searchPlayers("", { season: season || undefined, sort: "last_10", limit: 1 }),
    enabled: !seasonLoading,
  });
  const hasLastTen = lastTenQuery.data?.data[0]?.last_10_rank != null;
  const view = hasLastTen ? selectedView : "season";
  const querySort: PlayerSort = view === "last_10" && sort === "mvp" ? "last_10" : sort;

  const playersQuery = useQuery({
    queryKey: ["players", debounced, teamId, season, querySort, page],
    queryFn: () =>
      api.searchPlayers(debounced.trim(), {
        team_id: teamId || undefined,
        season: season || undefined,
        sort: querySort,
        limit: PAGE_SIZE,
        offset: page * PAGE_SIZE,
      }),
    // The MVP ladder follows the season, so wait for it instead of fetching twice.
    enabled: !seasonLoading,
  });
  const teamsQuery = useQuery({
    queryKey: ["teams"],
    queryFn: () => api.listTeams(),
  });

  const players = playersQuery.data?.data ?? [];
  const teamOptions = [...(teamsQuery.data?.data ?? [])].sort((a, b) =>
    a.abbreviation.localeCompare(b.abbreviation)
  );
  const total = playersQuery.data?.meta.total ?? 0;
  const from = total === 0 ? 0 : page * PAGE_SIZE + 1;
  const to = Math.min(total, (page + 1) * PAGE_SIZE);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="type-page">Players</h1>
        <p className="mt-1 text-sm text-ink-2">
          {formatNumber(total)} in directory. Select two or more players to compare them side by
          side.
        </p>
      </div>

      <PlayerValuePlot season={season} enabled={!seasonLoading} />

      <div className="flex flex-wrap items-center gap-3">
        <input
          value={search}
          onChange={(event) => {
            setSearch(event.target.value);
            setPage(0);
          }}
          placeholder="Search players"
          className={cn("field w-48", search.trim() && "field-query")}
        />
        {search.trim() ? (
          <span className="border border-border px-1.5 py-0.5 text-[11px] text-muted-foreground">
            fuzzy
          </span>
        ) : null}
        <select
          className={cn("field", teamId && "field-query")}
          value={teamId}
          onChange={(event) => {
            setTeamId(event.target.value);
            setPage(0);
          }}
        >
          <option value="">Team All</option>
          {teamOptions.map((team) => (
            <option key={team.team_id} value={team.team_id}>
              {team.abbreviation}
            </option>
          ))}
        </select>
        <div className="flex border border-border" role="group" aria-label="Sort players">
          {SORT_OPTIONS.map((option) => (
            <button
              key={option.value}
              type="button"
              aria-pressed={sort === option.value}
              onClick={() => {
                setSort(option.value);
                setPage(0);
              }}
              className={cn("seg-btn", sort === option.value && "seg-btn-active")}
            >
              {option.label}
            </button>
          ))}
        </div>
        {hasLastTen ? (
          <div className="flex border border-border" role="group" aria-label="Games">
            {GAMES_WINDOWS.map((option) => (
              <button
                key={option.value}
                type="button"
                aria-pressed={view === option.value}
                onClick={() => {
                  setSelectedView(option.value);
                  setPage(0);
                }}
                className={cn("seg-btn", view === option.value && "seg-btn-active")}
              >
                {option.label}
              </button>
            ))}
          </div>
        ) : null}
        <div className="ml-auto flex items-center gap-3">
          {selected.size > 0 ? (
            <span className="text-sm text-muted-foreground">{selected.size} selected</span>
          ) : null}
          <button
            type="button"
            disabled={selected.size < 2}
            onClick={() =>
              router.push(withSeason(`/players/compare?ids=${[...selected].join(",")}`, season))
            }
            className="btn-fill"
          >
            Compare selected →
          </button>
        </div>
      </div>

      {playersQuery.isPending ? (
        <LoadingState label="Searching players…" />
      ) : playersQuery.isError ? (
        <ErrorState message={queryErrorMessage(playersQuery.error)} />
      ) : players.length === 0 ? (
        <EmptyState
          title={debounced ? "No players match" : "No players yet"}
          message={debounced ? "Try a different name." : "Nothing to show yet."}
        />
      ) : (
        <div className="space-y-2">
          {view === "last_10" ? (
            <p className="text-sm text-ink-2">
              Each player&apos;s last 10 games, ranked by average MVP game score (10 games and 15
              minutes a game to rank). <span className="text-primary">▲</span>{" "}
              <span className="text-destructive">▼</span> moved past the player&apos;s usual swings.
            </p>
          ) : null}
          <div className="overflow-x-auto">
            <table className="data-table">
              <thead>
                <tr>
                  <th className="w-8" />
                  <th className="text-right">#</th>
                  <th>Name</th>
                  <th>Team</th>
                  <th>Pos</th>
                  <th className="text-right">{view === "last_10" ? "Avg MVP" : "MVP"}</th>
                  <th className="text-right">GP</th>
                  <th className="text-right">PPG</th>
                  <th className="text-right">RPG</th>
                  <th className="text-right">APG</th>
                  <th className="pl-4">{view === "last_10" ? "Last game" : "Status"}</th>
                </tr>
              </thead>
              <tbody>
                {players.map((player) => {
                  const stats = viewStats(player, view);
                  return (
                    <tr
                      key={player.player_id}
                      className={selected.has(player.player_id) ? "bg-row-selected" : undefined}
                    >
                      <td>
                        <Checkbox
                          checked={selected.has(player.player_id)}
                          onCheckedChange={() => togglePlayer(player.player_id)}
                        />
                      </td>
                      <td className="tabular text-right text-muted-foreground">
                        {stats.rank ?? "—"}
                      </td>
                      <td>
                        <Link
                          href={playerHref(player.full_name)}
                          className="text-primary hover:underline"
                        >
                          {player.full_name}
                        </Link>
                        {view === "last_10" ? (
                          <TrendMark direction={player.trend_direction} />
                        ) : null}
                      </td>
                      <td className="font-semibold">{player.team_abbreviation ?? "—"}</td>
                      <td className="whitespace-nowrap">{player.position ?? "—"}</td>
                      <td className="tabular text-right">{formatStat(stats.mvp)}</td>
                      <td className="tabular text-right">{formatNumber(stats.games)}</td>
                      <td className="tabular text-right">{formatStat(stats.ppg)}</td>
                      <td className="tabular text-right">{formatStat(stats.rpg)}</td>
                      <td className="tabular text-right">{formatStat(stats.apg)}</td>
                      <td className="pl-4 whitespace-nowrap text-muted-foreground">
                        {view === "last_10"
                          ? formatShortDate(player.last_10_end_date)
                          : player.is_active
                            ? "Active"
                            : "Inactive"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {total > 0 ? (
        <div className="flex items-center justify-between text-sm">
          <p className="text-muted-foreground">
            {from}–{to} of {formatNumber(total)} matches
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              disabled={page === 0}
              onClick={() => setPage((current) => Math.max(0, current - 1))}
              className="btn-ghost"
            >
              ← Prev
            </button>
            <button
              type="button"
              disabled={to >= total}
              onClick={() => setPage((current) => current + 1)}
              className="btn-ghost"
            >
              Next →
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}
